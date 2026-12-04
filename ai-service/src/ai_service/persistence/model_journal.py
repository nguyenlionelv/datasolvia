from uuid import uuid4

from ai_service.persistence.models import ModelAttemptRecord


class ModelJournal:
    def __init__(self, sessions):
        self.sessions = sessions

    async def record(self, attempt):
        async with self.sessions() as session:
            session.add(ModelAttemptRecord(
                id=str(uuid4()), run_id=attempt.run_id, invocation_id=attempt.invocation_id,
                request_id=attempt.request_id, prompt_version=attempt.prompt_version,
                attempt_number=attempt.number, provider=attempt.provider, model=attempt.model,
                status=attempt.status, duration_ms=attempt.duration_ms,
                input_tokens=attempt.usage.input_tokens, output_tokens=attempt.usage.output_tokens,
                total_tokens=attempt.usage.total_tokens, error_code=attempt.error_code,
            ))
            await session.commit()
