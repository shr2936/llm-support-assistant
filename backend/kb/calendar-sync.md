# Calendar sync

## Supported calendars
Harbourlight syncs two ways with Google Calendar and with any calendar that supports CalDAV. A read-only iCal feed is available for other tools.

## Sync timing
Changes from Google Calendar arrive within about one minute. CalDAV calendars are polled every 15 minutes. An iCal feed refreshes on the schedule of the app that subscribes to it, which can be several hours.

## Double bookings
Double bookings usually mean a busy calendar is not selected for conflict checking. Under Settings > Calendars, tick every calendar that should block time. Events marked "free" in the external calendar never block time.

## Reconnecting a calendar
If the calendar shows "Needs attention", the access grant has expired or was revoked. Choose Reconnect and approve access again. Bookings made while disconnected are written to the external calendar after reconnecting.
