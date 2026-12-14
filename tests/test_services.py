from datetime import date, time
from unittest.mock import patch

import pytest
from AppCalbot.models import Appointment, Event, TelegramUser
from AppCalbot.services import (
    register_telegram_user,
    respond_to_invitation,
    user_invitations_to_event,
)
from django.contrib.auth import get_user_model

User = get_user_model()

INVITEE_TG_ID = 111222333
STRANGER_TG_ID = 999888777


@pytest.fixture
def test_user(db):
    return User.objects.create_user(username="invitee_user", password="123")


@pytest.fixture
def test_event(db):
    return Event.objects.create(
        name="Командный синк",
        date=date(2026, 11, 20),
        time=time(14, 0),
        duration_minutes=60,
    )


@pytest.mark.django_db
def test_user_invitation_success_when_free(test_user, test_event):
    """Если слот свободен, возвращается True и создается Appointment со статусом pending."""
    busy_intervals = [
        {"date": date(2026, 11, 20), "start": time(10, 0), "end": time(11, 0)},
        {"date": date(2026, 11, 20), "start": time(16, 0), "end": time(17, 0)},
    ]

    with patch(
        "AppCalbot.services.get_user_busy_intervals",
        return_value=busy_intervals,
    ):
        result = user_invitations_to_event(test_user, test_event)

    appointment = Appointment.objects.get(user=test_user, event=test_event)
    assert result == (True, appointment.pk)
    assert appointment.status == "pending"
    assert appointment.date == test_event.date
    assert appointment.time == test_event.time


@pytest.mark.django_db
def test_user_invitation_fails_when_busy(test_user, test_event):
    """Если время события попадает в занятый интервал (не первый в списке), возвращается False."""
    busy_intervals = [
        {"date": date(2026, 11, 20), "start": time(9, 0), "end": time(10, 0)},
        {"date": date(2026, 11, 20), "start": time(13, 30), "end": time(14, 30)},
    ]

    with patch(
        "AppCalbot.services.get_user_busy_intervals",
        return_value=busy_intervals,
    ):
        result = user_invitations_to_event(test_user, test_event)

    assert result == (False, None)
    assert not Appointment.objects.filter(
        user=test_user, event=test_event
    ).exists()


@pytest.mark.django_db
def test_user_invitation_success_when_no_appointments(test_user, test_event):
    """Если у пользователя вообще нет занятых интервалов, приглашение проходит успешно."""
    with patch("AppCalbot.services.get_user_busy_intervals", return_value=[]):
        result = user_invitations_to_event(test_user, test_event)

    appointment = Appointment.objects.get(
        user=test_user, event=test_event, status="pending"
    )
    assert result == (True, appointment.pk)


# --- Ответ на приглашение и регистрация ---

@pytest.fixture
def invitee_profile(db, test_user):
    """Профиль Telegram для приглашённого пользователя."""
    return TelegramUser.objects.create(
        user=test_user,
        tg_user_id=INVITEE_TG_ID,
        tg_login="invitee_user",
    )


@pytest.fixture
def pending_appointment(db, test_user, test_event):
    """Встреча в статусе «ожидание», адресованная приглашённому пользователю."""
    return Appointment.objects.create(
        user=test_user,
        event=test_event,
        date=test_event.date,
        time=test_event.time,
        details=f"Приглашение на «{test_event.name}»",
        status="pending",
    )


@pytest.mark.django_db
def test_respond_to_invitation_accept(invitee_profile, pending_appointment):
    """Подтверждение переводит встречу в статус «подтверждено»."""
    result = respond_to_invitation(
        pending_appointment.pk, accept=True, tg_user_id=INVITEE_TG_ID
    )

    pending_appointment.refresh_from_db()
    assert pending_appointment.status == "confirmed"
    assert "подтвердили" in result


@pytest.mark.django_db
def test_respond_to_invitation_decline(invitee_profile, pending_appointment):
    """Отклонение переводит встречу в статус «отменено»."""
    result = respond_to_invitation(
        pending_appointment.pk, accept=False, tg_user_id=INVITEE_TG_ID
    )

    pending_appointment.refresh_from_db()
    assert pending_appointment.status == "cancelled"
    assert "отклонили" in result


@pytest.mark.django_db
def test_respond_to_invitation_not_found(invitee_profile):
    """Для несуществующей встречи возвращается сообщение об ошибке."""
    result = respond_to_invitation(999_999, accept=True, tg_user_id=INVITEE_TG_ID)

    assert "не найдена" in result


@pytest.mark.django_db
def test_respond_to_invitation_twice_keeps_first_decision(
    invitee_profile, pending_appointment
):
    """Повторный ответ не меняет уже принятое решение."""
    respond_to_invitation(pending_appointment.pk, accept=True, tg_user_id=INVITEE_TG_ID)
    result = respond_to_invitation(
        pending_appointment.pk, accept=False, tg_user_id=INVITEE_TG_ID
    )

    pending_appointment.refresh_from_db()
    assert pending_appointment.status == "confirmed"
    assert "уже обработано" in result


@pytest.mark.django_db
def test_respond_to_invitation_by_stranger_changes_nothing(
    invitee_profile, pending_appointment
):
    """Чужой пользователь не может изменить статус приглашения."""
    result = respond_to_invitation(
        pending_appointment.pk, accept=True, tg_user_id=STRANGER_TG_ID
    )

    pending_appointment.refresh_from_db()
    assert pending_appointment.status == "pending"
    assert "другому пользователю" in result


@pytest.mark.django_db
def test_respond_to_invitation_without_telegram_profile(pending_appointment):
    """Пользователь без профиля Telegram не может ответить на приглашение."""
    result = respond_to_invitation(
        pending_appointment.pk, accept=True, tg_user_id=INVITEE_TG_ID
    )

    pending_appointment.refresh_from_db()
    assert pending_appointment.status == "pending"
    assert "другому пользователю" in result


@pytest.mark.django_db
def test_register_telegram_user():
    """Регистрация создаёт профиль, повторная регистрация отклоняется."""
    assert "Укажите логин" in register_telegram_user("", tg_user_id=42)

    result = register_telegram_user("new_tg_user", tg_user_id=42)
    assert "зарегистрирован" in result
    assert TelegramUser.objects.filter(tg_user_id=42).count() == 1
    assert TelegramUser.objects.get(tg_user_id=42).user.username == "new_tg_user"

    assert "уже зарегистрированы" in register_telegram_user("new_tg_user", tg_user_id=42)
    assert TelegramUser.objects.filter(tg_user_id=42).count() == 1
