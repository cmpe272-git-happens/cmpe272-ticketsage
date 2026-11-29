"""Who gets notified about each ticket event, and what they read. No database or SQS."""

from app.events import EventType, TicketEvent
from app.workers.notifications import (
    PlannedNotification,
    TicketParticipants,
    plan_notifications,
)

REQUESTER = 10
AGENT = 20
TICKET = TicketParticipants(requester_id=REQUESTER, assignee_id=AGENT)


def event(event_type, actor_id=None, **data):
    return TicketEvent(event_type=event_type, ticket_id=5, actor_id=actor_id, data=data)


def recipients(planned):
    return [item.user_id for item in planned]


def test_ticket_created_confirms_to_requester():
    created = event(EventType.TICKET_CREATED, REQUESTER, title="VPN down", requester_id=REQUESTER)

    assert plan_notifications(created, None) == [
        PlannedNotification(REQUESTER, 'We received your ticket #5 "VPN down".')
    ]


def test_ticket_created_falls_back_to_actor_as_requester():
    assert recipients(plan_notifications(event(EventType.TICKET_CREATED, 3), None)) == [3]


def test_ticket_assigned_tells_assignee_and_requester():
    assigned = event(EventType.TICKET_ASSIGNED, 99, assignee_id=AGENT, support_group="Network Ops")

    assert plan_notifications(assigned, TICKET) == [
        PlannedNotification(AGENT, "Ticket #5 was assigned to you."),
        PlannedNotification(REQUESTER, "Your ticket #5 was assigned to Network Ops."),
    ]


def test_agent_assigning_themselves_is_not_notified():
    assigned = event(EventType.TICKET_ASSIGNED, AGENT, assignee_id=AGENT)

    assert recipients(plan_notifications(assigned, TICKET)) == [REQUESTER]


def test_status_change_tells_requester():
    changed = event(
        EventType.TICKET_STATUS_CHANGED, AGENT, from_status="assigned", to_status="in_progress"
    )

    assert plan_notifications(changed, TICKET) == [
        PlannedNotification(REQUESTER, "Your ticket #5 is now in progress.")
    ]


def test_status_change_to_resolved_or_closed_is_left_to_the_specific_event():
    for status in ("resolved", "closed"):
        changed = event(EventType.TICKET_STATUS_CHANGED, AGENT, to_status=status)
        assert plan_notifications(changed, TICKET) == []


def test_status_change_to_assigned_is_left_to_ticket_assigned():
    # "Assign to me" sends both events; TicketAssigned already tells the requester (#199).
    changed = event(EventType.TICKET_STATUS_CHANGED, AGENT, from_status="new", to_status="assigned")

    assert plan_notifications(changed, TICKET) == []


def test_group_change_with_the_same_assignee_says_routed():
    routed = event(
        EventType.TICKET_ASSIGNED,
        AGENT,
        assignee_id=None,
        previous_assignee_id=None,
        support_group="Network Ops",
    )

    assert plan_notifications(routed, TICKET) == [
        PlannedNotification(REQUESTER, "Your ticket #5 was routed to Network Ops.")
    ]


def test_new_assignee_after_routing_says_assigned():
    assigned = event(
        EventType.TICKET_ASSIGNED,
        99,
        assignee_id=AGENT,
        previous_assignee_id=None,
        support_group="Network Ops",
    )

    assert plan_notifications(assigned, TICKET) == [
        PlannedNotification(AGENT, "Ticket #5 was assigned to you."),
        PlannedNotification(REQUESTER, "Your ticket #5 was assigned to Network Ops."),
    ]


def test_messages_use_the_ticket_number_when_known():
    numbered = TicketParticipants(requester_id=REQUESTER, assignee_id=AGENT, number="INC-1005")
    changed = event(EventType.TICKET_STATUS_CHANGED, AGENT, to_status="in_progress")
    created = event(EventType.TICKET_CREATED, REQUESTER, title="VPN down", number="INC-1005")

    assert plan_notifications(changed, numbered) == [
        PlannedNotification(REQUESTER, "Your ticket INC-1005 is now in progress.")
    ]
    assert plan_notifications(created, None) == [
        PlannedNotification(REQUESTER, 'We received your ticket INC-1005 "VPN down".')
    ]


def test_public_comment_tells_everyone_but_the_author():
    comment = event(EventType.COMMENT_ADDED, AGENT, author_id=AGENT, internal=False)

    assert plan_notifications(comment, TICKET) == [
        PlannedNotification(REQUESTER, "New comment on your ticket #5.")
    ]


def test_internal_comment_is_never_shown_to_requester():
    comment = event(EventType.COMMENT_ADDED, 30, author_id=30, internal=True)

    assert recipients(plan_notifications(comment, TICKET)) == [AGENT]


def test_sla_events_go_to_assignee():
    warning = event(EventType.SLA_WARNING, minutes_remaining=15, priority="high")
    breached = event(EventType.SLA_BREACHED, minutes_overdue=7, priority="high")

    assert plan_notifications(warning, TICKET) == [
        PlannedNotification(AGENT, "SLA warning: ticket #5 is due in 15 minutes.")
    ]
    assert plan_notifications(breached, TICKET) == [
        PlannedNotification(AGENT, "SLA breached: ticket #5 is overdue by 7 minutes.")
    ]


def test_resolved_and_closed_go_to_requester():
    resolved = event(EventType.TICKET_RESOLVED, AGENT, resolution="Reset the VPN profile.")
    closed = event(EventType.TICKET_CLOSED, None, closed_reason="auto_closed")

    assert plan_notifications(resolved, TICKET) == [
        PlannedNotification(
            REQUESTER, "Your ticket #5 was resolved. Resolution: Reset the VPN profile."
        )
    ]
    assert recipients(plan_notifications(closed, TICKET)) == [REQUESTER]


def test_requester_closing_their_own_ticket_gets_nothing():
    closed = event(EventType.TICKET_CLOSED, REQUESTER, closed_reason="confirmed")

    assert plan_notifications(closed, TICKET) == []


def test_unknown_ticket_notifies_nobody():
    for event_type in EventType:
        if event_type is EventType.TICKET_CREATED:
            continue
        # No requester or assignee to look up, and no assignee_id in the data.
        assert plan_notifications(event(event_type, 1), None) == []


def test_one_message_per_user_even_when_they_have_two_roles():
    own_ticket = TicketParticipants(requester_id=AGENT, assignee_id=AGENT)
    comment = event(EventType.COMMENT_ADDED, 30, author_id=30)

    assert plan_notifications(comment, own_ticket) == [
        PlannedNotification(AGENT, "New comment on ticket #5.")
    ]


def test_long_messages_are_cut_to_the_column_size():
    resolved = event(EventType.TICKET_RESOLVED, AGENT, resolution="x" * 1000)

    [planned] = plan_notifications(resolved, TICKET)
    assert len(planned.message) == 500
