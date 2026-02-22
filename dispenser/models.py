from django.db import models
from django.utils import timezone


class StreakTracker(models.Model):
    """Singleton-style model — only one row should exist (pk=1)."""
    streak       = models.IntegerField(default=0)
    cap_attached = models.BooleanField(default=True)
    last_updated = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Streak: {self.streak}"

    @classmethod
    def get(cls):
        obj, _ = cls.objects.get_or_create(pk=1, defaults={"streak": 0, "cap_attached": True})
        return obj


class PillSchedule(models.Model):
    """A daily scheduled dose time (24-hour format)."""
    hour = models.IntegerField()    # 0-23
    minute = models.IntegerField()  # 0-59
    label = models.CharField(max_length=64, default="Dose")
    enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ["hour", "minute"]

    def __str__(self):
        return f"{self.label} at {self.hour:02d}:{self.minute:02d}"


class PillEvent(models.Model):
    """Log of every pill-taken or pill-missed event."""

    class EventType(models.TextChoices):
        TAKEN = "TAKEN", "Taken on time"
        MISSED = "MISSED", "Missed"
        MANUAL = "MANUAL", "Manual (debug)"

    event_type = models.CharField(max_length=10, choices=EventType.choices)
    timestamp = models.DateTimeField(default=timezone.now)
    streak_at_event = models.IntegerField()
    note = models.CharField(max_length=256, blank=True)

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.event_type} @ {self.timestamp:%Y-%m-%d %H:%M} (streak={self.streak_at_event})"


class PendingVibration(models.Model):
    """Vibration commands queued by the web UI and consumed by ble_bridge.py."""
    duration_ms = models.IntegerField(default=500)
    intensity   = models.IntegerField(default=80)  # 0–100
    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Vibrate {self.duration_ms}ms @ {self.intensity}%"
