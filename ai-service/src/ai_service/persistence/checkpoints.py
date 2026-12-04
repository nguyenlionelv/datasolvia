import asyncio

from langchain_core.messages import messages_from_dict, messages_to_dict

from ai_service.persistence.jobs import append_event
from ai_service.persistence.models import JobRecord, RunRecord
from ai_service.persistence.repositories import Repository


def encode_state(state):
    return {**state, "messages": messages_to_dict(state["messages"])}


def decode_state(checkpoint):
    return {**checkpoint, "messages": messages_from_dict(checkpoint["messages"])}


class Checkpoints:
    def __init__(self, sessions, run_id, owner):
        self.sessions = sessions
        self.run_id = run_id
        self.owner = owner

    async def save(self, state, events=()):
        async with self.sessions() as session:
            await Repository(session).begin_write()
            job = await session.get(JobRecord, self.run_id)
            run = await session.get(RunRecord, self.run_id)
            if run.status != "running" or job.claimed_by != self.owner or job.cancel_requested:
                raise asyncio.CancelledError
            job.checkpoint = encode_state(state)
            for kind, payload in events:
                await append_event(session, self.run_id, kind, payload)
            await session.commit()
