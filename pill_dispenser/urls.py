from django.urls import path, include

urlpatterns = [
    path("", include("dispenser.urls")),
]
