"""LiveKit voice agent: collects an appointment date and reports it on hang-up."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import httpx
from dotenv import load_dotenv
from livekit import api
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    RunContext,
    WorkerOptions,
    cli,
    function_tool,
    get_job_context,
)
from livekit.plugins import cartesia, deepgram, groq, silero

load_dotenv()

logger = logging.getLogger("appointment-agent")

API_BASE_URL = os.environ.get("API_BASE_URL", "http://localhost:5000")

INSTRUCTIONS = (
    "Tu es un assistant vocal francophone qui prend des rendez-vous. "
    "Étape 1 — Salue brièvement le client et demande-lui la date de rendez-vous "
    "souhaitée. "
    "Étape 2 — Dès que le client donne une date, appelle UNIQUEMENT l'outil "
    "`record_appointment` avec la date telle qu'exprimée par le client. "
    "N'appelle PAS `end_call` dans le même tour. Réponds ensuite oralement par "
    "un remerciement bref et invite le client à dire au revoir s'il n'a plus "
    "besoin de rien. "
    "Étape 3 — Appelle l'outil `end_call` UNIQUEMENT après que le client ait "
    "lui-même prononcé « au revoir » (ou un équivalent comme « bonne journée », "
    "« à bientôt »). Avant d'appeler `end_call`, dis-lui d'abord au revoir "
    "oralement. "
    "IMPORTANT : ne mentionne jamais les noms d'outils ni de balises XML "
    "(comme `<function=...>`) dans tes réponses orales. Utilise les outils via "
    "l'API de tool-calling structuré uniquement. "
    "Reste concis et naturel."
)


@dataclass
class CallState:
    appointment_date: str | None = None


class AppointmentAgent(Agent):
    def __init__(self) -> None:
        super().__init__(instructions=INSTRUCTIONS)

    @function_tool
    async def record_appointment(
        self, context: RunContext[CallState], date: str
    ) -> str:
        """Enregistre la date de rendez-vous donnée par le client.

        Args:
            date: La date de rendez-vous telle qu'exprimée par l'utilisateur.
        """
        context.userdata.appointment_date = date
        logger.info("Appointment recorded: %s", date)
        return "Date enregistrée."

    @function_tool
    async def end_call(self, context: RunContext[CallState]) -> None:
        """Raccroche l'appel après que l'utilisateur a dit au revoir."""
        logger.info("Ending call on user goodbye")
        await context.wait_for_playout()
        job_ctx = get_job_context()
        await job_ctx.api.room.delete_room(
            api.DeleteRoomRequest(room=job_ctx.room.name)
        )


async def report_end_of_call(room_name: str, state: CallState) -> None:
    payload = {
        "room_name": room_name,
        "appointment_date": state.appointment_date,
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(f"{API_BASE_URL}/end-of-call", json=payload)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        logger.exception("Failed to report end-of-call: %s", exc)


async def entrypoint(ctx: JobContext) -> None:
    await ctx.connect()

    state = CallState()
    session = AgentSession[CallState](
        userdata=state,
        stt=deepgram.STT(model="nova-2", language="fr"),
        llm=groq.LLM(model="llama-3.3-70b-versatile"),
        tts=cartesia.TTS(language="fr"),
        vad=silero.VAD.load(),
    )

    ctx.add_shutdown_callback(lambda: report_end_of_call(ctx.room.name, state))

    await session.start(agent=AppointmentAgent(), room=ctx.room)
    await session.generate_reply(
        instructions="Salue le client et demande-lui la date de rendez-vous souhaitée."
    )


if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))
