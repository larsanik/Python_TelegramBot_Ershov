from datetime import date, time

import pytest
from AppCalbot.admin import AppointmentAdmin
from AppCalbot.models import Appointment, Event
from django.contrib import admin
from django.contrib.auth import get_user_model

User = get_user_model()


def _make_appointment(status: str = "pending") -> Appointment:
    user = User.objects.create_user(username="admin_user", password="123")
    event = Event.objects.create(
        name="Планёрка",
        date=date(2026, 12, 20),
        time=time(10, 0),
        duration_minutes=45,
    )
    return Appointment.objects.create(
        user=user,
        event=event,
        date=event.date,
        time=event.time,
        details="Обсуждение задач спринта",
        status=status,
    )


def test_appointment_admin_registered():
    """Модель встреч настроена в админке Django."""
    model_admin = admin.site._registry[Appointment]
    assert isinstance(model_admin, AppointmentAdmin)
    assert "status_badge" in model_admin.list_display
    assert "event" in model_admin.list_display
    assert "date" in model_admin.list_display
    assert "time" in model_admin.list_display


def test_appointment_admin_filters_and_search():
    """Статусы и даты доступны в фильтрах, а поиск охватывает участника и событие."""
    model_admin = admin.site._registry[Appointment]
    assert "status" in model_admin.list_filter
    assert "date" in model_admin.list_filter
    assert model_admin.date_hierarchy == "date"
    assert "user__username" in model_admin.search_fields
    assert "user__telegram_profile__tg_login" in model_admin.search_fields
    assert "event__name" in model_admin.search_fields
    assert set(model_admin.list_select_related) == {"user", "event"}


@pytest.mark.django_db
def test_appointment_admin_status_badge():
    """Статус встречи отображается подписью из choices."""
    appointment = _make_appointment("pending")
    model_admin = admin.site._registry[Appointment]

    html = model_admin.status_badge(appointment)
    assert "ожидание" in html
    assert "#b8860b" in html

    appointment.status = "confirmed"
    confirmed_html = model_admin.status_badge(appointment)
    assert "подтверждено" in confirmed_html
    assert "#1a7f37" in confirmed_html

    appointment.status = "cancelled"
    assert "отменено" in model_admin.status_badge(appointment)


@pytest.mark.django_db
def test_appointment_admin_details_preview():
    """Детали в списке показываются сокращённо и обрабатывают пустое значение."""
    appointment = _make_appointment()
    model_admin = admin.site._registry[Appointment]

    assert model_admin.details_preview(appointment) == "Обсуждение задач спринта"

    appointment.details = ""
    assert model_admin.details_preview(appointment) == "—"

    appointment.details = "д" * 61
    assert model_admin.details_preview(appointment) == "д" * 60 + "…"
