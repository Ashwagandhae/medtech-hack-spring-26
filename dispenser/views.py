import json
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone

from .models import StreakTracker, PillEvent, PillSchedule, PendingVibration


# ---------------------------------------------------------------------------
# Main dashboard
# ---------------------------------------------------------------------------

def index(request):
    tracker = StreakTracker.get()
    events = PillEvent.objects.all()[:20]
    schedules = PillSchedule.objects.filter(enabled=True)
    context = {
        "streak": tracker.streak,
        "last_updated": tracker.last_updated,
        "events": events,
        "schedules": schedules,
        "server_time": timezone.now(),
    }
    return render(request, "dispenser/index.html", context)


# ---------------------------------------------------------------------------
# ESP32 API endpoints
# ---------------------------------------------------------------------------

@require_GET
def api_schedule(request):
    """ESP32 polls this to get the list of scheduled dose times."""
    schedules = list(
        PillSchedule.objects.filter(enabled=True).values("id", "hour", "minute", "label")
    )
    return JsonResponse({"schedules": schedules})


@csrf_exempt
@require_POST
def api_pill_taken(request):
    """ESP32 calls this when the pill compartment is opened on time."""
    tracker = StreakTracker.get()
    tracker.streak += 1
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.TAKEN,
        streak_at_event=tracker.streak,
        note="Reported by ESP32",
    )
    return JsonResponse({"status": "ok", "streak": tracker.streak})


@csrf_exempt
@require_POST
def api_pill_missed(request):
    """ESP32 calls this when a scheduled dose was not taken in time."""
    tracker = StreakTracker.get()
    tracker.streak = 0
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.MISSED,
        streak_at_event=0,
        note="Reported by ESP32",
    )
    return JsonResponse({"status": "ok", "streak": 0})


@require_GET
def api_status(request):
    """Convenience endpoint — ESP32 or dashboard can poll this."""
    tracker = StreakTracker.get()
    return JsonResponse({
        "streak": tracker.streak,
        "cap_attached": tracker.cap_attached,
        "last_updated": tracker.last_updated.isoformat(),
        "server_time": timezone.now().isoformat(),
    })


# ---------------------------------------------------------------------------
# Debug panel endpoints (called from the hidden UI panel)
# ---------------------------------------------------------------------------

@csrf_exempt
@require_POST
def debug_increment(request):
    tracker = StreakTracker.get()
    tracker.streak += 1
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.MANUAL,
        streak_at_event=tracker.streak,
        note="Debug: incremented",
    )
    return JsonResponse({"streak": tracker.streak})


@csrf_exempt
@require_POST
def debug_decrement(request):
    tracker = StreakTracker.get()
    tracker.streak = max(0, tracker.streak - 1)
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.MANUAL,
        streak_at_event=tracker.streak,
        note="Debug: decremented",
    )
    return JsonResponse({"streak": tracker.streak})


@csrf_exempt
@require_POST
def debug_reset(request):
    tracker = StreakTracker.get()
    tracker.streak = 0
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.MANUAL,
        streak_at_event=0,
        note="Debug: reset to 0",
    )
    return JsonResponse({"streak": 0})


@csrf_exempt
@require_POST
def debug_set(request):
    try:
        data = json.loads(request.body)
        value = int(data["value"])
    except (KeyError, ValueError, json.JSONDecodeError):
        return JsonResponse({"error": "provide {\"value\": <int>}"}, status=400)
    tracker = StreakTracker.get()
    tracker.streak = max(0, value)
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.MANUAL,
        streak_at_event=tracker.streak,
        note=f"Debug: set to {tracker.streak}",
    )
    return JsonResponse({"streak": tracker.streak})


@csrf_exempt
@require_POST
def debug_simulate_taken(request):
    """Fires the same logic as api_pill_taken for testing."""
    tracker = StreakTracker.get()
    tracker.streak += 1
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.TAKEN,
        streak_at_event=tracker.streak,
        note="Debug: simulated TAKEN",
    )
    return JsonResponse({"streak": tracker.streak})


@csrf_exempt
@require_POST
def debug_simulate_missed(request):
    """Fires the same logic as api_pill_missed for testing."""
    tracker = StreakTracker.get()
    tracker.streak = 0
    tracker.save()
    PillEvent.objects.create(
        event_type=PillEvent.EventType.MISSED,
        streak_at_event=0,
        note="Debug: simulated MISSED",
    )
    return JsonResponse({"streak": 0})


@csrf_exempt
@require_POST
def debug_cap_on(request):
    """Simulate cap attached (for testing without real sensor)."""
    tracker = StreakTracker.get()
    tracker.cap_attached = True
    tracker.save(update_fields=["cap_attached"])
    return JsonResponse({"cap_attached": True})


@csrf_exempt
@require_POST
def debug_cap_off(request):
    """Simulate cap removed (for testing without real sensor)."""
    tracker = StreakTracker.get()
    tracker.cap_attached = False
    tracker.save(update_fields=["cap_attached"])
    return JsonResponse({"cap_attached": False})


@csrf_exempt
@require_POST
def debug_clear_log(request):
    """Wipe the event log."""
    PillEvent.objects.all().delete()
    return JsonResponse({"status": "cleared"})


# ---------------------------------------------------------------------------
# Vibration API (used by debug panel UI + consumed by ble_bridge.py)
# ---------------------------------------------------------------------------

@csrf_exempt
@require_POST
def api_vibrate(request):
    """Queue a vibration command. Body: {"duration_ms": int, "intensity": int}"""
    try:
        data = json.loads(request.body)
    except json.JSONDecodeError:
        return JsonResponse({"error": "invalid JSON"}, status=400)
    PendingVibration.objects.create(
        duration_ms=int(data.get("duration_ms", 500)),
        intensity=max(0, min(100, int(data.get("intensity", 80)))),
    )
    return JsonResponse({"status": "queued"})


@csrf_exempt
def api_vibrate_next(request):
    """Consume the next pending vibration command (called by ble_bridge.py).
    Returns 200 + JSON when a command exists, 204 when the queue is empty.
    """
    cmd = PendingVibration.objects.first()
    if cmd is None:
        return JsonResponse({}, status=204)
    data = {"duration_ms": cmd.duration_ms, "intensity": cmd.intensity}
    cmd.delete()
    return JsonResponse(data)
