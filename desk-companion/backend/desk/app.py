import asyncio
import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, Header, Request, Response, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, FileResponse, HTMLResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.cors import CORSMiddleware

from .access import DEVICE_COOKIE
from .assistant_routes import assistant_routes
from .memory import memory_routes
from .memory_followups import memory_followup_routes
from .moments import moment_routes
from .nudges import nudge_routes
from .digest import digest_routes
from .saved_skills import saved_skill_routes
from .goals import goal_routes
from .held_choices import held_choice_routes
from .profile import profile_routes
from .notify import notice_routes
from .web_push import push_routes
from .persona import persona_routes
from .permissions import permission_routes
from .device_routes import device_routes
from .runtime import Runtime
from .workspace_data import PreferencesUpdate
from .voice import voice_routes
from .wake_listening import wake_routes
from .exchange_routes import exchange_routes
from .google_calendar import google_routes
from .mailbox import mailbox_routes
from .offline_calendar import offline_calendar_routes
from .purchase_cards import purchase_card_routes
from .phone import phone_snapshot
from .tasks import task_routes
from .jobs import job_routes
from .mail_followup_routes import mail_followup_routes
from .initiative import initiative_routes
from .personal_context import personal_routes
from .routines import routine_routes
from .sources import sources_routes
from .source_briefs import source_brief_routes
from .artifacts import artifact_routes
from .agent_runs import agent_run_routes
from .browser_jobs import browser_routes
from .connector_routes import connector_routes
from .work_search import work_search_routes
from .responsibilities import responsibility_routes
from .work_capacity import work_capacity_routes
from .public_captures import public_capture_routes
from .shopping.routes import shopping_routes
from .shopify_catalog_provider import IMAGE_ROOT as SHOPIFY_IMAGE_ROOT
from .travel_quotes.routes import trip_routes
from .connectors.contracts import load_connector_configs
from .backups import CHECK_INTERVAL_SECONDS
from .diagnostics import diagnostics_html, diagnostics_report
from .log import configure, log_event, redact_text

from .cookies import cookie_secure
from .session_cookie_scope import LoopbackCookieScope
from .schemas import CreateEvents, EventAction, Login, ReminderAction, SettingsInput
from .store import DomainError, Store


COOKIE = "desk_companion_session"


def create_app(
    directory=None,
    clock=None,
    password=None,
    scheduler=True,
    allow_replay=None,
    connector_configs=None,
    allow_watch_retention_migration=False,
    allow_public_capture_migration=False,
    public_capture_enabled=None,
    development_origin=None,
    commerce_worker=False,
):
    if public_capture_enabled is not None and type(public_capture_enabled) is not bool:
        raise DomainError("CAPTURE_CAPABILITY_INVALID", 422)
    runtime = (
        directory
        or os.environ.get("DESK_RUNTIME_DIR")
        or Path(__file__).resolve().parents[2] / ".runtime"
    )
    configure()
    store = Store(
        runtime,
        clock=clock,
        password=password,
        allow_watch_retention_migration=allow_watch_retention_migration,
        allow_public_capture_migration=allow_public_capture_migration,
    )
    if connector_configs is None:
        config_path = os.environ.get("DESK_MCP_CONFIG_PATH")
        connector_configs = load_connector_configs(config_path) if config_path else ()
    services = Runtime(
        store,
        allow_replay=os.environ.get("DESK_ALLOW_REPLAY") == "1"
        if allow_replay is None
        else allow_replay,
        connector_configs=connector_configs,
        public_capture_enabled=os.environ.get("DESK_PUBLIC_CAPTURE_ENABLED") == "1"
        if public_capture_enabled is None
        else public_capture_enabled,
    )
    attempts = defaultdict(deque)

    from .commerce_chat import follow_orders

    schedule = (
        ("rules", lambda: services.tick(), 1),
        ("public_data", lambda: services.data.poll_weather(), 10),
        ("commerce_receipts", lambda: follow_orders(services), 15),
        ("commerce_price_watches", services.price_watches.advance, 15),
        ("personal_plans", services.personal_plans.tick, 30),
        ("text_session_cleanup", lambda: services.text_ai.sessions.reap(), 15),
        ("mail_sources", lambda: services.mail_followups.poll_source_once(), 15),
        ("initiative", lambda: services.initiative.advance(), 15),
        ("computer_jobs", lambda: services.jobs.run_one(), 0.5),
        ("responsibilities", lambda: services.responsibilities.advance(), 1),
        ("agent_runs", lambda: services.agent_runs.advance_one(), 0.5),
        ("browser_jobs", lambda: services.browser_jobs.advance_one(), 0.5),
        ("connectors", lambda: services.connectors.advance_one(), 0.5),
        ("local_backup", lambda: services.backups.tick(), CHECK_INTERVAL_SECONDS),
    )

    @asynccontextmanager
    async def lifespan(app):
        async def worker(name, action, interval):
            while True:
                try:
                    await asyncio.to_thread(action)
                    services.worker_health[name] = "ready"
                except Exception:
                    # Keep transient failures from silently killing a scheduler.
                    # Expose a safe status, never raw provider/private error text.
                    services.worker_health[name] = "retrying_after_error"
                await asyncio.sleep(interval)

        if scheduler:
            services.public_captures.start()
        if scheduler or commerce_worker:
            services.live_flight_checkouts.start_lookups()
            services.text_ai.sessions.start_cleanup()
        workers = [
            asyncio.create_task(worker(name, action, interval))
            for name, action, interval in schedule
            if scheduler or (commerce_worker and name in {"commerce_receipts", "commerce_price_watches", "personal_plans", "text_session_cleanup"})
        ]
        if scheduler and services.notify.locked:
            workers.append(asyncio.create_task(worker("locked_reminders", services.notify.locked.tick, 10)))
        try:
            yield
        finally:
            if services.notify.locked:
                services.notify.locked.stop()
            failure = None
            for stop in (
                services.live_flight_checkouts.stop_lookups,
                services.public_captures.stop,
                services.shop_catalogue.close,
                services.agent_runs.shutdown,
                services.browser_jobs.shutdown,
                services.connectors.shutdown,
                services.jobs.shutdown,
                services.mail_followups.shutdown,
                services.initiative.shutdown,
                services.text_ai.sessions.shutdown,
            ):
                try:
                    stop()
                except BaseException as error:
                    if failure is None:
                        failure = error
            for running in workers:
                running.cancel()
            await asyncio.gather(*workers, return_exceptions=True)
            if failure is not None:
                raise failure

    app = FastAPI(title="Desk Companion", version="0.1.0", lifespan=lifespan)
    app.add_middleware(LoopbackCookieScope)
    app.state.store = store
    app.state.runtime = services
    app.state.scheduled = tuple((name, interval) for name, _action, interval in schedule)
    public_origin = os.environ.get("DESK_PUBLIC_ORIGIN", "").rstrip("/")
    from .shared_desk import SharedBoundary, SharedDesk

    shared = services.shared_desk = SharedDesk.configured()
    allowed_origins = {
        f"http://{host}{port}"
        for host in ("localhost", "127.0.0.1", "testserver")
        for port in ("", ":5190", ":8831", ":5191", ":8832")
    }
    if development_origin:
        dev = urlsplit(development_origin)
        if (dev.scheme != "http" or dev.hostname not in {"localhost","127.0.0.1"} or not dev.port
                or dev.path or dev.query or dev.fragment or dev.username or dev.password):
            raise ValueError("Specify one loopback development origin")
        allowed_origins.add(development_origin)
    # The Mac-to-Pi SSH launcher binds this port on Mac loopback only.
    allowed_origins.update({"http://127.0.0.1:8891", "http://localhost:8891"})
    allowed_hosts = ["localhost", "127.0.0.1", "testserver"]
    if public_origin:
        parts = urlsplit(public_origin)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or parts.path
            or parts.query
            or parts.fragment
            or parts.username
        ):
            raise ValueError("DESK_PUBLIC_ORIGIN must be a single HTTPS origin")
        allowed_origins.add(public_origin)
        allowed_hosts.append(parts.hostname)
    if os.environ.get("DESK_NATIVE_CLIENTS") == "1":
        allowed_origins.add("capacitor://localhost")
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["capacitor://localhost"],
            allow_credentials=True,
            allow_methods=["GET", "POST", "DELETE"],
            allow_headers=[
                "Authorization",
                "Content-Type",
                "Prefer",
                "X-Desk-Request",
                "X-Operation-Id",
                "X-Desk-Native",
                "X-Desk-Wake-Audio",
                "X-Desk-Login",
            ],
        )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=allowed_hosts)

    from .flight_booking import card_frame

    @app.middleware("http")
    async def local_request_boundary(request, call_next):
        if request.url.hostname == card_frame.HOST:
            # This host reaches two static resources only, even with a desk cookie.
            return card_frame.static_response(request, static_root, services.live_flight_checkouts.nuitee.account()["connected"])

        def access_log(status):
            log_event(
                "http",
                method=request.method,
                path=request.url.path,
                query=redact_text(request.url.query),
                status=status,
            )

        origin = request.headers.get("origin")
        if shared and request.url.path.startswith("/api/") and "x-desk-login" in request.headers:
            from .shared_desk import login_tag

            # This is a stale-client guard only. All authentication and the
            # operation's own authorization checks are still required below.
            token = request.cookies.get(COOKIE)
            if not token or request.headers.getlist("x-desk-login") != [login_tag(token)]:
                return JSONResponse({"error": {"code": "AUTH_REQUIRED"}}, status_code=401,
                                    headers={"Cache-Control": "no-store"})
        if origin:
            if origin not in allowed_origins:
                access_log(403)
                return JSONResponse({"error": {"code": "ORIGIN_NOT_ALLOWED"}}, status_code=403)
        if request.method not in {"GET", "HEAD", "OPTIONS"} and request.url.path.startswith(
            "/api/"
        ):
            if request.headers.get("x-desk-request") != "1":
                access_log(403)
                return JSONResponse({"error": {"code": "REQUEST_HEADER_REQUIRED"}}, status_code=403)
        response = await call_next(request)
        access_log(response.status_code)
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable"
            if request.url.path.startswith("/assets/") and response.status_code == 200
            else "no-store"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        # The app's explicit local preview needs both devices in production too.
        # Browser permission and the UI's separate share action still apply.
        response.headers.setdefault(
            "Permissions-Policy", "camera=(self), microphone=(self), geolocation=(self)"
        )
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request, error):
        return JSONResponse({"error": {"code": error.code}}, status_code=error.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request, error):
        fields = [".".join(str(v) for v in e["loc"][1:]) for e in error.errors()]
        return JSONResponse(
            {"error": {"code": "VALIDATION_FAILED", "fields": fields}}, status_code=422
        )

    def authenticated(request: Request):
        bearer = request.headers.get("Authorization", "").removeprefix("Bearer ")
        principal = services.access.principal(
            request.cookies.get(COOKIE), request.cookies.get(DEVICE_COOKIE), bearer
        )
        if not principal:
            raise DomainError("AUTH_REQUIRED", 401)
        return principal

    def owner(request: Request):
        if not store.session_valid(request.cookies.get(COOKIE)):
            raise DomainError("OWNER_SIGN_IN_REQUIRED", 403)
        return {"kind": "owner", "id": "owner", "name": "Owner"}

    def agent(request: Request):
        token = request.headers.get("Authorization", "").removeprefix("Bearer ")
        if not services.access.agent_valid(token):
            raise DomainError("AGENT_AUTH_REQUIRED", 401)

    def limit(bucket, request, count, seconds):
        identity = (bucket, request.client.host if request.client else "local")
        queue = attempts[identity]
        now = time.monotonic()
        while queue and queue[0] < now - seconds:
            queue.popleft()
        if len(queue) >= count:
            raise DomainError("TRY_LATER", 429)
        queue.append(now)

    def operation_id(x_operation_id: str = Header(default="")):
        if x_operation_id.startswith("assistant-confirm/"):
            raise DomainError("RESERVED_OPERATION_ID", 422)
        return x_operation_id

    @app.get("/api/health")
    def health():
        return {"service": "desk-companion", "status": "ok",
                **({"classroom_commerce": True} if services.live_flight_checkouts.classroom else {})}

    from .owner_session import local_owner_available
    from .merchant_sites import local_receipts

    def automatic_owner(request: Request):
        return local_owner_available(
            request,
            public_origin=public_origin,
            enabled=os.environ.get("DESK_AUTO_OWNER", "1") == "1",
        )

    def local_preview(request: Request):
        # Compatibility for already installed clients using the old preview API.
        return local_owner_available(
            request,
            public_origin=public_origin,
            enabled=os.environ.get("DESK_LOCAL_PREVIEW") == "1",
        )

    def session_payload(request, principal):
        from .shared_desk import login_tag

        with store.connection() as conn:
            return {
                "username": "owner",
                **({"login_tag": login_tag(request.cookies[COOKIE])}
                   if shared and principal["kind"] == "owner" else {}),
                "settings": store.settings(conn),
                "principal": principal,
                "local_preview": local_preview(request),
                "automatic_owner": automatic_owner(request),
            }

    def connect_owner(request, response):
        token = request.cookies.get(COOKIE)
        if not store.session_valid(token):
            token = store.create_owner_session()
            local_receipts.reconnect(services, request, token)
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="strict",
            secure=cookie_secure(request),
            max_age=8 * 3600,
            path="/api",
        )

    @app.get("/api/session-mode")
    def session_mode(request: Request):
        from .shared_desk import login_tag

        token = request.cookies.get(COOKIE)
        signed_in = bool(shared and store.session_valid(token))
        return {
            **({"shared_service": True, "test_card_origin": shared.card,
                "signed_in": signed_in} if shared else {}),
            **({"login_tag": login_tag(token)} if signed_in else {}),
            "local_preview": local_preview(request),
            "automatic_owner": automatic_owner(request),
        }

    @app.post("/api/session/connect")
    def connect_session(request: Request, response: Response):
        if not automatic_owner(request):
            raise DomainError("LOCAL_OWNER_UNAVAILABLE", 403)
        limit("connect", request, 20, 60)
        connect_owner(request, response)
        return session_payload(request, {"kind": "owner", "id": "owner", "name": "Owner"})

    @app.post("/api/session/preview")
    def preview_session(request: Request, response: Response):
        if not local_preview(request):
            raise DomainError("LOCAL_PREVIEW_DISABLED", 403)
        limit("preview", request, 20, 60)
        connect_owner(request, response)
        return {"local_preview": True}

    @app.post("/api/session")
    def login(payload: Login, request: Request, response: Response):
        ip = request.client.host if request.client else "local"
        queue = attempts[ip]
        now = time.monotonic()
        while queue and queue[0] < now - 60:
            queue.popleft()
        if len(queue) >= 10:
            raise DomainError("TRY_LATER", 429)
        queue.append(now)
        token = store.authenticate(payload.username, payload.password)
        queue.clear()
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="strict",
            secure=cookie_secure(request),
            max_age=8 * 3600,
            path="/api",
        )
        return {"username": "owner"}

    @app.get("/api/session", dependencies=[Depends(authenticated)])
    def session(request: Request, response: Response, principal=Depends(authenticated)):
        if token := request.cookies.get(DEVICE_COOKIE):
            if services.access.principal(device_token=token):
                response.set_cookie(
                    DEVICE_COOKIE,
                    token,
                    httponly=True,
                    samesite="strict",
                    secure=cookie_secure(request),
                    max_age=365 * 86400,
                    path="/api",
                )
        return session_payload(request, principal)

    @app.delete("/api/session", dependencies=[Depends(authenticated)])
    def logout(request: Request, response: Response, principal=Depends(authenticated)):
        device_principal = services.access.principal(
            device_token=request.cookies.get(DEVICE_COOKIE),
            bearer=request.headers.get("Authorization", "").removeprefix("Bearer "),
        )
        if request.cookies.get(COOKIE):
            store.logout(request.cookies[COOKIE])
        if device_principal or principal["kind"] != "owner":
            from uuid import uuid4

            services.access.revoke((device_principal or principal)["id"], uuid4().hex)
        response.delete_cookie(COOKIE, path="/api")
        response.delete_cookie(DEVICE_COOKIE, path="/api")
        if local_receipts.COOKIE in request.cookies:
            response.delete_cookie(local_receipts.COOKIE, path="/api")
        return {"signed_out": True}

    @app.get("/api/revision", dependencies=[Depends(authenticated)])
    def revision():
        return {"revision": store.revision()}

    @app.get("/api/phone/snapshot", dependencies=[Depends(authenticated)])
    def phone(principal=Depends(authenticated)):
        owner_visible = principal.get("kind") == "owner" and services.personal_context.visible(principal)
        snapshot = phone_snapshot(services)
        if not owner_visible:
            snapshot["notification_preview"] = "generic"
        return {**snapshot, "owner_reminders": owner_visible
                and services.notify.locked is not None and services.notify.locked.active()}

    @app.get("/api/calendar", dependencies=[Depends(authenticated)])
    def calendar(start: datetime, end: datetime, display: bool = False, principal=Depends(authenticated)):
        from .task_agenda import deadlines
        posture = services.posture.snapshot()
        hide_when_away = (
            display
            and posture["preferences"]["enabled"]
            and posture["preferences"]["privacy_when_away"]
            and (not posture["connected"] or posture["status"] in {"absent", "unknown", "paused"})
        )
        with store.connection() as conn:
            snapshot = store.snapshot(start, end, conn=conn)
            if hide_when_away or principal["kind"] != "owner":
                from .calendar import redact

                snapshot["occurrences"] = [redact(o, True) for o in snapshot["occurrences"]]
                snapshot["reminders"] = store.reminder_list(conn, {"hide_private": True})
            tasks = services.tasks.agenda_rows(conn, conceal_private=hide_when_away or principal["kind"] != "owner")
            snapshot["task_deadlines"] = deadlines(tasks, start, end)
        snapshot["automatic_privacy"] = bool(hide_when_away)
        snapshot["device"] = services.device_status()
        return snapshot

    @app.post("/api/events", dependencies=[Depends(authenticated), Depends(owner)])
    def create_events(payload: CreateEvents, key=Depends(operation_id)):
        return store.create(payload, key)

    @app.get("/api/events/{event_id}")
    def read_event(event_id: str, principal=Depends(authenticated)):
        with store.connection() as conn:
            event = store.event(conn, event_id)
            if event["visibility"] == "private" and principal["kind"] != "owner":
                raise DomainError("EVENT_NOT_FOUND", 404)
            return event

    @app.post("/api/events/{event_id}/actions", dependencies=[Depends(authenticated), Depends(owner)])
    def event_action(event_id: str, payload: EventAction, key=Depends(operation_id)):
        return store.event_action(event_id, payload, key)

    @app.post("/api/reminders/{reminder_id}/actions", dependencies=[Depends(authenticated), Depends(owner)])
    def reminder_action(reminder_id: str, payload: ReminderAction, key=Depends(operation_id)):
        return store.reminder_action(reminder_id, payload, key)

    @app.post("/api/settings", dependencies=[Depends(authenticated), Depends(owner)])
    def settings(payload: SettingsInput, key=Depends(operation_id)):
        saved = store.update_settings(payload, key)
        if payload.hide_private:
            services.mail_replies.conceal()
        return saved

    @app.get("/api/records", dependencies=[Depends(authenticated), Depends(owner)])
    def records(
        kind: str = "all", source: str = "all", start: date | None = None, end: date | None = None
    ):
        return {
            "records": services.data.record_rows(
                kind, source, str(start) if start else None, str(end) if end else None
            )
        }

    @app.get("/api/records.csv", dependencies=[Depends(authenticated), Depends(owner)])
    def records_csv(
        kind: str = "all", source: str = "all", start: date | None = None, end: date | None = None
    ):
        return Response(
            services.data.records_csv(
                kind=kind,
                source=source,
                start=str(start) if start else None,
                end=str(end) if end else None,
            ),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="desk-records.csv"'},
        )

    @app.post("/api/workspace/preferences", dependencies=[Depends(authenticated)])
    def workspace_preferences(
        payload: PreferencesUpdate, key=Depends(operation_id), principal=Depends(authenticated)
    ):
        if (
            payload.preferences.weather_location == "automatic"
            and principal["kind"] != "owner"
            and services.data.preferences()["weather_location"] != "automatic"
        ):
            raise DomainError("OWNER_REQUIRED", 403)
        return services.data.update(payload, key, owner=principal["kind"] == "owner")

    @app.post("/api/announcements/claim", dependencies=[Depends(authenticated)])
    def announcement(payload: dict):
        return services.data.claim_announcement(
            str(payload.get("client_id", "")),
            services.posture.snapshot(),
            services.tasks.listing(display=True)["tasks"],
        )

    @app.get("/api/diagnostics", dependencies=[Depends(owner)])
    def diagnostics():
        return diagnostics_report(services, app.version)

    @app.get("/api/diagnostics/page", dependencies=[Depends(owner)])
    def diagnostics_page():
        report = diagnostics_report(services, app.version)
        return HTMLResponse(
            diagnostics_html(report),
            headers={
                "Content-Security-Policy": (
                    "default-src 'none'; style-src 'unsafe-inline'; "
                    "base-uri 'none'; frame-ancestors 'none'"
                )
            },
        )

    app.include_router(device_routes(services, authenticated, owner, agent, operation_id, limit))
    from .tabletop.routes import tabletop_routes
    from .weather import weather_routes

    app.include_router(tabletop_routes(runtime, authenticated))
    app.include_router(weather_routes(services.data, authenticated))
    app.include_router(task_routes(services, authenticated, operation_id))
    app.include_router(job_routes(services, owner, operation_id))
    app.include_router(mail_followup_routes(services, owner, operation_id))
    app.include_router(initiative_routes(services, owner, operation_id))
    app.include_router(permission_routes(services, owner, operation_id))
    app.include_router(memory_routes(services, owner, operation_id))
    app.include_router(memory_followup_routes(services, owner, operation_id))
    app.include_router(moment_routes(services, owner, operation_id))
    app.include_router(nudge_routes(services, owner, operation_id))
    app.include_router(notice_routes(services, owner, operation_id))
    app.include_router(push_routes(services, owner, operation_id))
    app.include_router(goal_routes(services, owner, operation_id))
    app.include_router(held_choice_routes(services, owner, operation_id))
    app.include_router(digest_routes(services, owner, operation_id))
    app.include_router(saved_skill_routes(services, owner, operation_id))
    app.include_router(profile_routes(services, owner, operation_id))
    app.include_router(persona_routes(services, owner, operation_id))
    app.include_router(assistant_routes(services, authenticated, operation_id))
    from .shopify_catalogue import routes as shop_catalogue_routes
    app.include_router(shop_catalogue_routes(services, authenticated))
    from .price_watch_routes import routes as price_watch_routes
    app.include_router(price_watch_routes(services,authenticated))
    from .personal_plans.routes import routes as plan_routes
    app.include_router(plan_routes(services, owner, operation_id))
    app.include_router(personal_routes(services, owner, operation_id))
    app.include_router(routine_routes(services, owner, operation_id))
    app.include_router(responsibility_routes(services, owner, operation_id))
    app.include_router(sources_routes(services, owner, operation_id))
    app.include_router(source_brief_routes(services, owner, operation_id))
    app.include_router(artifact_routes(services, owner, operation_id))
    app.include_router(agent_run_routes(services, owner, operation_id))
    app.include_router(browser_routes(services, owner, operation_id))
    app.include_router(connector_routes(services, owner, operation_id))
    app.include_router(work_search_routes(services, owner))
    app.include_router(work_capacity_routes(services, owner))
    app.include_router(public_capture_routes(services, owner, operation_id))
    app.include_router(shopping_routes(services, owner, operation_id))
    app.include_router(voice_routes(services, authenticated, agent, allowed_origins, limit))
    app.include_router(wake_routes(services, owner, allowed_origins))
    app.include_router(exchange_routes(services, authenticated, owner, operation_id))
    app.include_router(google_routes(services, owner, operation_id))
    app.include_router(purchase_card_routes(services, owner, operation_id))
    app.include_router(mailbox_routes(services, owner, operation_id))
    from .outbound_mail import outbound_mail_routes

    app.include_router(outbound_mail_routes(services, owner, operation_id))
    from .app_connections import app_connections_routes

    app.include_router(app_connections_routes(services, owner))
    app.include_router(offline_calendar_routes(services, owner, operation_id))
    app.include_router(trip_routes(services, owner, operation_id))
    if services.site_offers.card_test.path and not shared:
        from .merchant_sites import trial_checkout
        trial_checkout.routes(app, services.site_offers)
    static_root = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if shared:
        app.add_middleware(SharedBoundary, desk=shared, dist=static_root)

    @app.get("/{path:path}", include_in_schema=False)
    def static(path: str, request: Request):
        if (
            path == "api"
            or path.startswith("api/")
            or any(part.startswith(".") for part in Path(path).parts)
        ):
            raise HTTPException(404)
        candidate = (static_root / path).resolve()
        if not candidate.is_relative_to(static_root.resolve()):
            raise HTTPException(404)
        if not candidate.is_file():
            if Path(path).suffix:
                raise HTTPException(404)
            candidate = static_root / "index.html"
        if not candidate.is_file():
            raise HTTPException(
                503, "Frontend not built. Run npm ci and npm run build in frontend/."
            )
        payment_origin = None
        if services.live_flight_checkouts.nuitee.account()["connected"]:
            payment_origin = shared.card if shared else card_frame.frame_origin(request)
        frame_policy = f"; frame-src 'self' {payment_origin}" if payment_origin else ""
        pictures = f" {SHOPIFY_IMAGE_ROOT}" if candidate == static_root / "index.html" else ""
        return FileResponse(
            candidate,
            headers={
                "Content-Security-Policy": (
                    "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
                    "style-src 'self' 'unsafe-inline'; font-src 'self'; "
                    f"img-src 'self' data: blob:{pictures}; connect-src 'self'; "
                    "worker-src 'self'; media-src 'self' blob:; object-src 'none'; "
                    "base-uri 'self'; frame-ancestors 'none'" + frame_policy
                )
            },
        )

    return app
