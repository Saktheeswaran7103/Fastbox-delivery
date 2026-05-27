"""
delivery/urls.py
----------------
URL routing for the FastBox delivery API.
"""

from django.urls import path
from .views import SimulateView, SimulateFileView, ExampleInputView

urlpatterns = [
    # Run simulation from JSON body
    path("simulate/", SimulateView.as_view(), name="simulate"),

    # Run simulation from uploaded JSON file
    path("simulate/file/", SimulateFileView.as_view(), name="simulate-file"),

    # Get the bundled example input
    path("simulate/example/", ExampleInputView.as_view(), name="simulate-example"),
]
