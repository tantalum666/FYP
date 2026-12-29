"""Route an explicit spoken plan request even if Live only gives generic advice.

One caller caption can have a local read and a delayed Responses delegation.
They share the rendered result. Only a real provider call has a wire call_id.
"""

from uuid import uuid4

from ..conversation import preceding_user
from .brief import local_request


class SpokenTrip:
    def __init__(self):
        self.local_name = "plan_trip"
        self.candidate = None
        self.local = None
        self.answer = None
        self.announce = False
        self.local_id = None
        self.presented = None
        self.latest_request = None

    def supersede(self, turns):
        """A late clause can change the meaning before the comparison is published."""
        turn = turns.current
        if (
            self.local
            and turn
            and self.local[0] == turn.id
            and self.local_id in turn.pending
            and self.answer is None
        ):
            # Release only our locally scheduled read. Keep any provider calls
            # and the cancellation record on the original turn intact.
            turns.delivered(turn.id, self.local_id, {"error": "TOOL_CANCELLED"})
            turn.seen_calls.discard(self.local_id)
        self.local_id = None

    def observe(self, protocol, chat, session, visual, turn, *, personal_intent=None):
        self.candidate = self.local = self.answer = None
        self.announce = False
        self.latest_request = None
        if (
            not turn
            or visual
            or not chat
            or chat.attachment_ids
            or self.presented
            and self.presented[:2] != (turn.id, protocol.input_group)
        ):
            self.presented = None
        if (
            not turn
            or not chat
            or visual
            or chat.attachment_ids
            or "plan_trip" not in (protocol.classroom_quotes or ())
        ):
            return False
        group = protocol.input_group
        if group is None:
            return False
        previous = preceding_user(chat, (session, group)).get("shown_offer")
        request = None
        if personal_intent and "prepare_owner_plan" in protocol.classroom_quotes:
            request = personal_intent(protocol.input_words, chat, (session, group))
            if request and request.kind not in {"meal", "project", "preferences", "list", "trip", "revise"}:
                return False
        self.local_name = "prepare_owner_plan" if request else "plan_trip"
        request = request or local_request(protocol.input_words, bool(previous and previous[0] in {"trip", "trip_retry"}))
        if (previous and previous[0] == "trip_retry" and request and self.local_name == "plan_trip"
                and request.action not in {"retry", "plan"}):
            return False
        if not request or (self.local_name == "plan_trip" and
                request.action not in {"plan", "revise", "select", "show", "refresh", "retry"}):
            return False
        self.latest_request = request.model_dump(mode="json", exclude_none=True)
        self.candidate = (turn.id, group, protocol.input_sequence, request)
        return True

    def due(self, turns, protocol, rtc=None):
        turn = turns.current
        if not self.candidate or not turn:
            return None
        turn_id, group, sequence, request = self.candidate
        if (
            turn.id != turn_id
            or group != protocol.input_group
            or sequence != protocol.input_sequence
            or turn.seen_calls
            or turn.first_received_ms is not None
            or protocol.cancel_requested
            or protocol.closing
        ):
            self.candidate = None
            return None
        if (
            turns.capture_turn_id is not None
            or turn.last_user_words_at is None
            or not protocol.response_idle.is_set()
            or protocol.provider_paused
            or turns.clock() - turn.last_user_words_at < 1.25
        ):
            return None
        # Network gaps between transcript fragments are not pauses in the
        # caller's recording. Wait for the reflected 24 kHz audio to catch
        # up, with a bounded grace for sessions missing media timestamps.
        last = protocol.captions.groups[-1]
        if (
            rtc
            and last["id"] == group
            and last.get("user_end") is not None
            and rtc.received_samples / 24 - last["user_end"] < 1100
            and turns.clock() - turn.last_user_words_at < 4
        ):
            return None
        # Never create a booking or open a checkout on a transcript timer.
        # A complete read-only request uses the app dispatcher and its owner checks.
        self.candidate = None
        call_id = "desk-trip-" + uuid4().hex
        self.local_id = call_id
        self.local = (turn.id, group, sequence)
        return {
            "name": self.local_name,
            "id": call_id,
            "arguments": request.model_dump(mode="json", exclude_none=True),
            "_turn_id": turn.id,
            "_quote_group": group,
            "_quote_words": protocol.input_words,
            "_desk_trip": True,
        }

    def applies(self, event, protocol, turns):
        return (
            self.local is not None
            and turns.current is not None
            and event.get("name") == self.local_name
            and self.local
            == (event.get("_turn_id"), event.get("_quote_group"), protocol.input_sequence)
            and self.local[0] == turns.current.id
            and self.local[1] == protocol.input_group
        )

    def remember(self, event, request, grounded, sequence):
        if request and event.get("_quote_group") is not None and not grounded.get("error"):
            self.presented = (
                event["_turn_id"],
                event["_quote_group"],
                dict(request),
                dict(grounded),
                sequence,
                event.get("name"),
            )

    def shared(self, event, protocol, turns, request):
        # A second part of the same sentence can restate the same preference.
        # Bind this to the actual displayed turn and complete normalized request.
        if (
            self.presented
            and turns.current
            and event.get("name") == self.presented[5]
            and self.presented[:2] == (turns.current.id, protocol.input_group)
            and self.presented[:3] == (event.get("_turn_id"), event.get("_quote_group"), request)
            and (self.presented[4] == protocol.input_sequence or self.latest_request == request)
        ):
            self.announce = False
            return dict(self.presented[3])
        return None

    def delivered(self, event, result, turns, protocol):
        if not self.applies(event, protocol, turns) or result.get("error"):
            return False
        self.answer = dict(result)
        self.announce = bool(result.get("spoken_summary"))
        return True

    def announcement(self, turns, protocol):
        turn = turns.current
        if not self.announce:
            return None
        if (
            not turn
            or self.local != (turn.id, protocol.input_group, protocol.input_sequence)
            or protocol.cancel_requested
            or protocol.closing
            or protocol.provider_paused
            or turn.first_received_ms is not None
            or turn.assistant_words_received
            or turn.wait_until is not None
            and turns.clock() >= turn.wait_until
        ):
            self.announce = False
            return None
        if (
            turn.pending
            or not turn.tool_delivered
            or turns.capture_turn_id is not None
            or not protocol.response_idle.is_set()
            or protocol.drop_tail
        ):
            return None
        self.announce = False
        # The trip service constructs this short sentence from normalized
        # prices, calendar scope and curated names, excluding provider text.
        return protocol.spoken_instruction(
            "The desktop prepared a plan. Read just the following verified summary "
            "once now in the caller's language. Do not invoke tools or repeat the search.\n"
            + self.answer["spoken_summary"][:440]
        )
