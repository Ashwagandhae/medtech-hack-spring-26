from django.urls import path
from . import views

urlpatterns = [
    # Dashboard
    path("", views.index, name="index"),

    # ESP32 API
    path("api/schedule/", views.api_schedule, name="api_schedule"),
    path("api/pill-taken/", views.api_pill_taken, name="api_pill_taken"),
    path("api/pill-missed/", views.api_pill_missed, name="api_pill_missed"),
    path("api/status/", views.api_status, name="api_status"),

    # Vibration API
    path("api/vibrate/",      views.api_vibrate,      name="api_vibrate"),
    path("api/vibrate/next/", views.api_vibrate_next, name="api_vibrate_next"),

    # Debug panel API
    path("debug/increment/", views.debug_increment, name="debug_increment"),
    path("debug/decrement/", views.debug_decrement, name="debug_decrement"),
    path("debug/reset/", views.debug_reset, name="debug_reset"),
    path("debug/set/", views.debug_set, name="debug_set"),
    path("debug/simulate-taken/", views.debug_simulate_taken, name="debug_simulate_taken"),
    path("debug/simulate-missed/", views.debug_simulate_missed, name="debug_simulate_missed"),
    path("debug/clear-log/", views.debug_clear_log, name="debug_clear_log"),
    path("debug/cap-on/",  views.debug_cap_on,  name="debug_cap_on"),
    path("debug/cap-off/", views.debug_cap_off, name="debug_cap_off"),
]
