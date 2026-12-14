from datetime import date, time
from unittest.mock import AsyncMock, MagicMock

import pytest
from AppCalbot.models import Appointment, BotStatistics, Event, TelegramUser
from django.contrib.auth import get_user_model
from src.telegram_calendar_bot import (
    help_handler,
    invitation_callback_handler,
    start_handler,
)

User = get_user_model()


@pytest.mark.asyncio
async def test_help_handler():
    # Создаем имитацию объектов update и context от Telegram
    update = MagicMock()
    update.message.reply_text = AsyncMock()
    context = MagicMock()

    # Вызываем асинхронный обработчик
    await help_handler(update, context)

    # Проверяем, что бот вызвал reply_text ровно 1 раз и в тексте есть нужные команды
    update.message.reply_text.assert_called_once()
    sent_text = update.message.reply_text.call_args[0][0]
    assert "/create_event" in sent_text
    assert "/display_event" in sent_text


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
async def test_start_handler_updates_statistics():
    update = MagicMock()
    update.message.chat_id = 123456789
    update.message.from_user.id = 123456789
    update.message.from_user.username = "test_user"
    update.message.reply_text = AsyncMock()

    context = MagicMock()

    # Запускаем /start первый раз за день
    await start_handler(update, context)

    # Проверяем, что приветственное сообщение отправлено и статистика выросла на 1
    update.message.reply_text.assert_called_once()
    stat = await BotStatistics.objects.afirst()
    assert stat is not None
    assert stat.user_count == 1


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    "action, expected_status, expected_text",
    [
        ("invite_accept", "confirmed", "подтвердили"),
        ("invite_decline", "cancelled", "отклонили"),
    ],
)
async def test_invitation_callback_handler_updates_status(
    action, expected_status, expected_text
):
    """Inline-кнопка подтверждения/отклонения меняет статус встречи участника."""
    tg_user_id = 555444333
    user = await User.objects.acreate_user(username="callback_user", password="123")
    event = await Event.objects.acreate(
        name="Синк по задачам",
        date=date(2026, 12, 20),
        time=time(12, 0),
        duration_minutes=30,
    )
    appointment = await Appointment.objects.acreate(
        user=user,
        event=event,
        date=event.date,
        time=event.time,
        status="pending",
    )
    await TelegramUser.objects.acreate(
        user=user, tg_user_id=tg_user_id, tg_login="callback_user"
    )

    query = MagicMock()
    query.answer = AsyncMock()
    query.edit_message_text = AsyncMock()
    query.data = f"{action}:{appointment.pk}"
    query.from_user.id = tg_user_id

    update = MagicMock()
    update.callback_query = query

    await invitation_callback_handler(update, MagicMock())

    query.answer.assert_awaited_once()
    query.edit_message_text.assert_awaited_once()
    sent_text = query.edit_message_text.call_args.kwargs["text"]
    assert expected_text in sent_text

    refreshed = await Appointment.objects.aget(pk=appointment.pk)
    assert refreshed.status == expected_status
