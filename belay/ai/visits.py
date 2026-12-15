"""Remember where a user had read up to when they opened a channel.

The client posts /last_read/update about once a second while a channel is
open, so last_read_messages is always "now" by the time the user could ask
for a catch-up. To know what was new to them, each heartbeat goes through
record_heartbeat(): if the previous heartbeat for that channel is older than
VISIT_GAP_SECONDS, a new visit has started and the read position from before
the update is saved as read_before_visit.
"""

import time

VISIT_GAP_SECONDS = 30


def record_heartbeat(db, user_id, channel_id, previous_read_id, now=None):
    """Call before last_read_messages is moved forward.

    previous_read_id is the user's last read message id before this update
    (None or 0 if they have never read the channel).
    """
    now = time.time() if now is None else now
    row = db.execute(
        'SELECT last_heartbeat FROM channel_visits WHERE user_id = ? AND channel_id = ?',
        (user_id, channel_id)).fetchone()
    if row is None or now - row[0] > VISIT_GAP_SECONDS:
        db.execute(
            'INSERT INTO channel_visits (user_id, channel_id, read_before_visit, last_heartbeat) '
            'VALUES (?, ?, ?, ?) ON CONFLICT (user_id, channel_id) '
            'DO UPDATE SET read_before_visit = excluded.read_before_visit, '
            '              last_heartbeat = excluded.last_heartbeat',
            (user_id, channel_id, previous_read_id or 0, now))
    else:
        db.execute(
            'UPDATE channel_visits SET last_heartbeat = ? WHERE user_id = ? AND channel_id = ?',
            (now, user_id, channel_id))
    db.commit()


def read_before_visit(db, user_id, channel_id):
    """Last message id the user had read before their current visit.

    Falls back to their stored last_read (or 0) when no visit was recorded,
    e.g. for a channel opened before this feature was deployed.
    """
    row = db.execute(
        'SELECT read_before_visit FROM channel_visits WHERE user_id = ? AND channel_id = ?',
        (user_id, channel_id)).fetchone()
    if row is not None:
        return row[0]
    row = db.execute(
        'SELECT message_id FROM last_read_messages WHERE user_id = ? AND channel_id = ?',
        (user_id, channel_id)).fetchone()
    return (row[0] or 0) if row else 0
