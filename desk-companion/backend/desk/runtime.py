"""Local workspace services and explicit capability state."""

import hashlib
import json
import os
import platform

from .access import AccessService
from .assistant import AssistantService
from .outputs import OutputRequest, OutputService
from .posture_service import PostureService
from .posture_browser import BrowserPosture
from .daily_checkin import current_checkin
from .initiative import Initiative
from .store import DomainError
from .workspace_data import WorkspaceData
from .voice import VoiceService
from .wake_listening import WakeListening
from .exchange import ExchangeService
from .google_calendar import GoogleCalendar
from .mailbox import MailboxService
from .mail_followups import MailFollowups
from .outbound_mail import OutboundMail
from .microsoft_apps import MicrosoftApps
from .offline_calendar import OfflineCalendarService
from .purchase_cards import PurchaseCardService
from .tasks import TaskService
from .text_ai import TextAssistant
from .openai_spend import DailySpend
from .jobs import JobService
from .backups import LocalBackups
from .memory import MemoryService
from .memory_followups import MemoryFollowUpService
from .digest import DigestService
from .moments import MomentService
from .goals import GoalService
from .saved_skills import SavedSkillService
from .held_choices import HeldChoiceService
from .nudges import NudgeService
from .notify import Notifier
from .web_push import HttpPushSender, PushService, push_enabled
from .persona import PersonaService
from .profile import ProfileService
from .permissions import PermissionService

from .retained_chat import RetainedChat
from .personal_context import PersonalContext
from .personal_memory import PersonalMemoryAdapter
from .conversations import ConversationService
from .home_history import HomeHistory
from .routines import RoutineService
from .sources import SourceService
from .source_briefs import SourceBriefService
from .artifacts import ArtifactService
from .agent_runs import AgentRunService
from .conversation_work import ConversationWork
from .browser_jobs import BrowserService
from .connectors.service import build_connector_service
from .connectors.agent_adapter import connector_adapters
from .application_work import adapters as application_adapters
from .work_search import WorkSearchService
from .responsibilities import ResponsibilityService
from .work_capacity import WorkCapacityService
from .public_capture_schema import SCHEMA_VERSION
from .public_captures import PublicCaptureService
from .shopping.service import ShoppingService
from .travel_quotes.service import TravelQuoteService


class Runtime:
    def __init__(
        self, store, allow_replay=False, connector_configs=(), *, public_capture_enabled=False
    ):
        if store.schema_version != SCHEMA_VERSION:
            raise DomainError("SCHEMA_MIGRATION_REQUIRED")
        with store.connection() as conn:
            if conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='personal_memories'"
            ).fetchone():
                raise DomainError("PERSONAL_MEMORY_MIGRATION_REQUIRED")
        self.store = store
        # A clean install and the shared service must use the same route.
        # Neither a missing key nor an old sandbox flag opts into a retired supplier.
        travel_supplier = os.getenv("DESK_TRAVEL_SUPPLIER", "nuitee")
        if travel_supplier not in {"letsfg", "nuitee"}:
            raise ValueError("DESK_TRAVEL_SUPPLIER must be letsfg or nuitee")
        self.letsfg_enabled = travel_supplier == "letsfg"
        self.openai_spend = DailySpend(
            os.environ.get("DESK_OPENAI_DAILY_LEDGER"), store.clock,
            owner_testing=os.environ.get("DESK_OPENAI_OWNER_TESTING") == "meter_only",
        )
        self.allow_replay = allow_replay
        self.access = AccessService(store)
        self.posture = PostureService(store)
        self.browser_posture = BrowserPosture(self)
        self.outputs = OutputService(store)
        self.tasks = TaskService(self)
        self.goals = GoalService(self)
        self.held_choices = HeldChoiceService(self)
        self.memory = MemoryService(self)
        self.personal_context = PersonalContext(self)
        self.saved_skills = SavedSkillService(self)
        self.memories = PersonalMemoryAdapter(self)
        self.conversations = ConversationService(self)
        self.home_history = HomeHistory(self)
        self.responsibilities = ResponsibilityService(self)
        self.routines = RoutineService(self)
        self.profile = ProfileService(self)
        self.persona = PersonaService(self)
        self.jobs = JobService(self)
        self.worker_health = {}
        self.assistant = AssistantService(self)
        self.permissions = PermissionService(self)
        self.data = WorkspaceData(store)
        self.nudges = NudgeService(self)
        self.moments = MomentService(self)
        self.digests = DigestService(self)
        self.notify = Notifier(
            self.store,
            runtime=self,
            push=PushService(
                self.store, HttpPushSender(), self.store.directory / "vapid-private.pem"
            )
            if push_enabled()
            else None,
        )
        from .locked_reminders import LockedReminders
        self.notify.locked = LockedReminders.configured(self)
        self.memory_followups = MemoryFollowUpService(self)
        self.voice = VoiceService(self)
        self.wake = WakeListening(self)
        self.exchange = ExchangeService(self)
        self.backups = LocalBackups(self)
        self.google = GoogleCalendar(self)
        self.microsoft = MicrosoftApps(self)
        self.outbound_mail = OutboundMail(self)
        self.offline_calendar = OfflineCalendarService(self)
        self.text_ai = TextAssistant(self)
        self.retained_chat = RetainedChat(self)
        self.sources = SourceService(self)
        self.source_briefs = SourceBriefService(self)
        self.artifacts = ArtifactService(self)
        self.browser_jobs = BrowserService(self)
        self.connectors = build_connector_service(self, connector_configs)
        self.agent_tool_adapters = {**connector_adapters(self.connectors), **application_adapters()}
        self.agent_runs = AgentRunService(self)
        self.conversation_work = ConversationWork(self)
        self.work_search = WorkSearchService(self)
        self.work_capacity = WorkCapacityService(self)
        self.public_captures = PublicCaptureService(self, enabled=public_capture_enabled)
        self.shopping = ShoppingService(self)
        self.trips = TravelQuoteService(self)
        from .flight_booking.service import FlightBookings
        self.flight_bookings = FlightBookings(self)
        from .flight_booking.live_oauth import LetsFGAccount
        from .flight_booking.live_provider import LiveFlightProvider
        self.letsfg_auth = LetsFGAccount(self)
        self.live_flight_provider = LiveFlightProvider(self)
        from .shop_checkout.service import ShopOrders
        self.shop_orders = ShopOrders(self)
        from .shopify_catalogue import ShopCatalogue
        self.shop_catalogue = ShopCatalogue(self)
        from .merchant_sites.service import SiteOffers
        self.site_offers = SiteOffers(self)
        self.store.operation_guard = self.agent_runs.guard_operation
        self.mailbox = MailboxService(self)
        self.mail_followups = MailFollowups(self)
        from .mail_reply_reminder import MailReplyReminders

        self.mail_replies = MailReplyReminders(self)
        self.notify.owner_projection = self.mail_replies.project_notice
        self.initiative = Initiative(self)
        self.purchase_cards = PurchaseCardService(self)
        from .flight_booking.live_checkout import LiveFlightCheckouts
        self.live_flight_checkouts = LiveFlightCheckouts(self)
        from .hotel_checkout import HotelCheckouts
        from .hotel_rates import HotelRates
        self.hotel_checkouts = HotelCheckouts(self)
        self.hotel_rates = HotelRates()
        from .trip_planning.service import TripPlans
        self.trip_plans = TripPlans(self)
        from .price_watches import PriceWatches
        self.price_watches=PriceWatches(self)
        from .personal_plans.service import PersonalPlans
        self.personal_plans = PersonalPlans(self)
        self.store.on_owner_signout = self._signed_out
        self.posture.on_prompt = self.on_posture_prompt

    def _signed_out(self, db, owner):
        from .merchant_sites.local_receipts import revoke
        self.personal_plans.signed_out(db, owner)
        revoke(db, owner)

    def on_posture_prompt(self, event):
        # Replayed observations must never move connected live hardware.
        state = self.outputs.snapshot()
        if event.get("source") != "live" or state["source"] != "live":
            return
        key = hashlib.sha256(json.dumps(event, sort_keys=True).encode()).hexdigest()
        for kind, preset in [("light", "attention"), ("arm", "attention")]:
            try:
                self.outputs.request(
                    OutputRequest(kind=kind, preset=preset), "feedback/" + kind + "/" + key
                )
            except DomainError:
                pass  # Screen feedback remains available when an output cannot execute.

    def owner_spend_scope(self, principal):
        spend = self.openai_spend
        authenticated = (spend.owner_testing and principal and principal.get("kind") == "owner"
                         and self.store.session_valid(principal.get("session")))
        return spend.owner_request(authenticated)

    def snapshot(self, principal, *, owner_session=None):
        private = self.personal_context.visible(principal)
        result = {
            **({"classroom_commerce": True} if self.live_flight_checkouts.classroom else {}),
            **({"test_purchases": {
                "shop": self.shop_orders.accepts_new_baskets or self.shop_catalogue.dev_orders.enabled,
                "flights": self.live_flight_checkouts.test_purchase_available,
            }} if private and principal.get("kind") == "owner" else {}),
            "personal_context_visible": private,
            "computer": self.jobs.capabilities(),
            "workers": dict(self.worker_health),
            "tasks": self.tasks.snapshot(conceal_private=not private),
            "text_ai": self.text_ai.snapshot(),
            "posture": self.posture.snapshot(),
            "outputs": self.outputs.snapshot(),
            "principal": principal,
            "replay_available": self.allow_replay,
            "runtime": "mac_local" if platform.system() == "Darwin" else "linux_local",
            "voice": self.voice.snapshot(),
            "calendar_extras": self.data.snapshot(),
            "google": self.google.import_status(owner_session, include_result=False)
            if principal["kind"] == "owner" and owner_session else self.google.snapshot(),
            "output_history": self.outputs.history(),
        }
        if principal["kind"] == "owner":
            if private and getattr(self, "shared_desk", None):
                result["checkout_change"] = getattr(self, "checkout_change", "initial")
                # A restart retires the in-memory chat handles, not the owner's
                # durable plans or checkout receipts. Never expose a session id.
                result["chat_instance"] = self.text_ai.sessions.sessions.instance
            result["home_history"] = self.home_history.status()
            result["pairing"] = self.access.listing()
            result["permissions"] = self.permissions.snapshot()
            result["initiative"] = self.initiative.snapshot()
        result["check_in"] = current_checkin(self, principal, result["tasks"], result["posture"], result.get("initiative"))
        return result

    def device_status(self):
        posture, outputs = self.posture.snapshot(), self.outputs.snapshot()
        return {
            "camera": "connected" if posture["connected"] else "not_connected",
            "posture": posture["status"],
            "source": posture["source"] or "none",
            "voice": self.voice.snapshot()["state"],
            "arm": "connected"
            if outputs["connected"] and "arm" in outputs["capabilities"]
            else "not_connected",
            "weather": self.data.snapshot()["weather"]["status"],
            "external_calendar": "connected"
            if self.google.snapshot()["connected"]
            else "not_connected",
            "runtime": "mac_local" if platform.system() == "Darwin" else "linux_local",
        }

    def tick(self):
        self.store.tick()
        self.exchange.expire_files()
        self.posture.tick()
        self.tasks.tick()
        self.mailbox.release_quiet_notices()
        self.shopping.release_quiet_notices()
        self.trips.release_quiet_notices()
        self.offline_calendar.release_quiet_notices()
        self.memories.expire()
        self.memory_followups.tick()
        self.nudges.tick()
        self.goals.tick()
        self.jobs.expire()
        self.routines.tick()
        self.voice.work.cleanup()
        self.purchase_cards.release_quiet_notices()
