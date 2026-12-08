import asyncio
import json
import os

from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.apps.jsonrpc import A2AFastAPIApplication
from a2a.server.events import EventQueue
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.tasks import InMemoryTaskStore
from a2a.types import (
    Artifact,
    TaskState,
    TaskStatus,
    TaskStatusUpdateEvent,
    TaskArtifactUpdateEvent,
    TextPart,
    AgentCard,
    AgentCapabilities,
    AgentSkill,
)

from fastapi.middleware.cors import CORSMiddleware

from investigator_graph import investigator_graph
from payload import payload

from fastapi import Request
from fastapi.responses import JSONResponse
from sap import xssec
import cfenv


class InvestigatorExecutor(AgentExecutor):
    # Bridges the A2A task lifecycle to the LangGraph multi-agent investigation graph.
    async def execute(self, context: RequestContext, event_queue: EventQueue) -> None:
        # Signal to the caller that work has started.
        await event_queue.enqueue_event(
            TaskStatusUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                status=TaskStatus(state=TaskState.working),
                final=False,
            )
        )

        user_input = context.get_user_input()
        # Accept either a JSON object with structured fields or a plain string.
        try:
            parsed = json.loads(user_input)
            user_request = parsed.get("user_request", user_input)
            suspect_names = parsed.get("suspect_names", user_input)
        except (json.JSONDecodeError, TypeError):
            user_request = user_input
            suspect_names = user_input

        # investigator_graph.invoke() is synchronous, so run it in a thread pool
        # to avoid blocking the event loop.
        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(
            None,
            lambda: investigator_graph.invoke({
                "payload": payload,
                "suspect_names": suspect_names,
                "appraisal_result": None,
                "evidence_analysis": None,
                "intelligence_report": None,
                "final_conclusion": None,
                "messages": [],
            }),
        )

        final_text = result["final_conclusion"] or "Investigation completed but no conclusion was reached."

        # Publish the graph's final report as a named artifact.
        await event_queue.enqueue_event(
            TaskArtifactUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                artifact=Artifact(
                    artifactId="investigation_result",
                    parts=[TextPart(text=final_text)],
                    name="investigation_result",
                ),
            )
        )
        await event_queue.enqueue_event(
            TaskStatusUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                status=TaskStatus(state=TaskState.completed),
                final=True,
            )
        )

    async def cancel(self, context: RequestContext, event_queue: EventQueue) -> None:
        await event_queue.enqueue_event(
            TaskStatusUpdateEvent(
                task_id=context.task_id,
                context_id=context.context_id,
                status=TaskStatus(state=TaskState.canceled),
                final=True,
            )
        )


# Resolve the public URL from Cloud Foundry's VCAP_APPLICATION env var when deployed; fall back to localhost.
app_url = (
    lambda d: f"https://{d.get('application_uris', [])[0]}"
    if d.get("application_uris")
    else None
)(json.loads(os.environ.get("VCAP_APPLICATION", "{}")))
if not app_url:
    app_url = "http://localhost:8080"

# Declares the agent's identity and capabilities so A2A clients can discover what it can do.
agent_card = AgentCard(
    name="Investigator Graph",
    description="Multi-agent art theft investigation graph exposed as an A2A server",
    url=app_url,
    version="1.0.0",
    capabilities=AgentCapabilities(streaming=False),
    skills=[
        AgentSkill(
            id="investigate",
            name="Investigate Art Theft",
            description="Investigates art theft cases by appraising losses and analyzing evidence",
            tags=["investigation", "art", "insurance", "theft"],
            inputModes=["text/plain"],
            outputModes=["text/markdown"],
        )
    ],
    defaultInputModes=["text/plain"],
    defaultOutputModes=["text/markdown"],
)
handler = DefaultRequestHandler(
    agent_executor=InvestigatorExecutor(),
    task_store=InMemoryTaskStore(),
)
app = A2AFastAPIApplication(agent_card=agent_card, http_handler=handler).build()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Read the bound XSUAA service once at startup; every request is checked against it.
env = cfenv.AppEnv()
xsuaa_service = env.get_service(label="xsuaa")
xsappname = xsuaa_service.credentials["xsappname"]


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Agent discovery and health stay open so A2A clients (and Joule) can fetch the Agent Card unauthenticated.
    if request.url.path in ("/health", "/.well-known/agent-card.json", "/.well-known/agent.json"):
        return await call_next(request)

    token = request.headers.get("authorization", "").removeprefix("Bearer ")
    if not token:
        return JSONResponse(status_code=401, content={"detail": "Missing token"})

    try:
        security_context = xssec.create_security_context(token, xsuaa_service.credentials)
        if not security_context.check_scope(f"{xsappname}.run"):
            return JSONResponse(status_code=403, content={"detail": "Missing required scope"})
    except Exception as e:
        return JSONResponse(status_code=401, content={"detail": str(e)})

    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))