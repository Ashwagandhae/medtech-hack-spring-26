import json
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST, require_GET
from django.utils import timezone

from .models import StreakTracker, PillEvent, PillSchedule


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
def debug_clear_log(request):
    """Wipe the event log."""
    PillEvent.objects.all().delete()
    return JsonResponse({"status": "cleared"})
