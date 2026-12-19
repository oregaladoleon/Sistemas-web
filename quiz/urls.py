from django.urls import path

from . import views

app_name = "quiz"

urlpatterns = [
    path("", views.elegir, name="elegir"),
    path("<slug:slug>/", views.test, name="test"),
]
