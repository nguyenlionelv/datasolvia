from sqlalchemy import func, select

from ai_service.persistence.models import ConversationTurnRecord, MemorySummaryRecord, utc_now
from ai_service.persistence.repositories import Repository


async def record_turn(session, run, job):
    if job is None or job.kind != "agent" or run.status not in {"succeeded", "failed"}:
        return
    if await session.get(ConversationTurnRecord, run.id) is not None:
        return
    sequence = await session.scalar(select(func.max(ConversationTurnRecord.sequence)).where(
        ConversationTurnRecord.dataset_id == run.dataset_id,
    ))
    question = job.payload["text"]
    for answer in job.answers:
        question += "\nBổ sung: " + answer["answer"]
    session.add(ConversationTurnRecord(
        run_id=run.id, dataset_id=run.dataset_id, session_id=run.session_id,
        version_id=job.payload["input_version_id"], sequence=(sequence or 0) + 1,
        question=question, answer=run.result["text"] if run.result else run.error["message"],
        status=run.status,
    ))


class MemoryStore:
    def __init__(self, sessions):
        self.sessions = sessions

    async def context(self, dataset_id, version_id, session_id):
        async with self.sessions() as session:
            summary = await session.get(MemorySummaryRecord, dataset_id)
            cursor = summary.last_summarized_seq if summary else 0
            condition = (ConversationTurnRecord.dataset_id == dataset_id,
                         ConversationTurnRecord.version_id == version_id)
            recent = (await session.scalars(select(ConversationTurnRecord).where(
                *condition, ConversationTurnRecord.session_id == session_id,
            ).order_by(ConversationTurnRecord.sequence.desc()).limit(10))).all()
            # Cặp chưa tóm tắt được giới hạn theo ngân sách context ở lớp AgentMemory
            pending = (await session.scalars(select(ConversationTurnRecord).where(
                *condition, ConversationTurnRecord.sequence > cursor,
            ).order_by(ConversationTurnRecord.sequence))).all()
            turns = sorted({turn.run_id: turn for turn in [*recent, *pending]}.values(), key=lambda turn: turn.sequence)
            entries = [entry for entry in summary.entries if entry["version_id"] == version_id] if summary else []
            return entries, turns

    async def batch(self, dataset_id):
        async with self.sessions() as session:
            summary = await session.get(MemorySummaryRecord, dataset_id)
            cursor = summary.last_summarized_seq if summary else 0
            turns = (await session.scalars(select(ConversationTurnRecord).where(
                ConversationTurnRecord.dataset_id == dataset_id, ConversationTurnRecord.sequence > cursor,
            ).order_by(ConversationTurnRecord.sequence).limit(5))).all()
            return {"entries": summary.entries if summary else [], "cursor": cursor,
                    "revision": summary.revision if summary else 0}, turns

    async def publish(self, dataset_id, previous, entries, turns):
        async with self.sessions() as session:
            await Repository(session).begin_write()
            summary = await session.get(MemorySummaryRecord, dataset_id)
            revision = summary.revision if summary else 0
            if revision != previous["revision"]:
                return False
            if summary is None:
                summary = MemorySummaryRecord(dataset_id=dataset_id)
                session.add(summary)
            summary.entries = entries
            summary.sources = [*(summary.sources or []), *[
                {"turn_id": turn.run_id, "session_id": turn.session_id, "version_id": turn.version_id,
                 "sequence": turn.sequence} for turn in turns
            ]]
            summary.last_summarized_seq = turns[-1].sequence
            summary.revision = revision + 1
            summary.updated_at = utc_now()
            await session.commit()
            return True
