"""Route an explicit spoken travel wish even if Live only gives generic advice.

One caller caption can have a local read and a delayed Responses delegation.
They share the rendered result. Only a real provider call has a wire call_id.
"""

from uuid import uuid4

from ..conversation import preceding_user
from .brief import local_request


class SpokenTrip:
    def __init__(self):
        self.candidate = None
        self.local = None
        self.answer = None
        self.announce = False
        self.local_id = None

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

    def observe(self, protocol, chat, session, visual, turn):
        self.candidate = self.local = self.answer = None
        self.announce = False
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
        request = local_request(protocol.input_words, bool(previous and previous[0] == "trip"))
        if not request or request.action not in {"plan", "revise", "select", "show", "refresh"}:
            return False
        self.candidate = (turn.id, group, protocol.input_sequence, request)
        return True

    def due(self, turns, protocol):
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
        # Never create a booking or open a checkout on a transcript timer.
        # A complete read-only request uses the app dispatcher and its owner checks.
        self.candidate = None
        call_id = "desk-trip-" + uuid4().hex
        self.local_id = call_id
        self.local = (turn.id, group, sequence)
        return {
            "name": "plan_trip",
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
            and event.get("name") == "plan_trip"
            and self.local
            == (event.get("_turn_id"), event.get("_quote_group"), protocol.input_sequence)
            and self.local[0] == turns.current.id
            and self.local[1] == protocol.input_group
        )

    def shared(self, event, protocol, turns):
        if self.answer and self.applies(event, protocol, turns):
            self.announce = False
            return dict(self.answer)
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
            "The desktop completed this trip comparison. Read just the following verified summary "
            "once now in the caller's language. Do not invoke tools or repeat the search.\n"
            + self.answer["spoken_summary"][:440]
        )
