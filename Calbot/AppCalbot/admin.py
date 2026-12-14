from django.contrib import admin
from django.utils.html import format_html

from .models import Appointment, BotStatistics, Event, TelegramUser, UserDailyEntry


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    """Встречи пользователей с наглядным отображением статуса."""

    # Цвет текста и фона бейджа для каждого статуса встречи
    STATUS_STYLES = {
        'pending': ('#b8860b', '#fff8e1'),
        'confirmed': ('#1a7f37', '#e8f5e9'),
        'cancelled': ('#b42318', '#fdecea'),
    }

    list_display = (
        'id',
        'event',
        'user',
        'date',
        'time',
        'status_badge',
        'details_preview',
    )
    list_display_links = ('id', 'event')
    list_filter = ('status', 'date', 'event')
    search_fields = (
        'user__username',
        'user__telegram_profile__tg_login',
        'event__name',
        'details',
    )
    date_hierarchy = 'date'
    ordering = ('-date', '-time')
    list_select_related = ('user', 'event')
    list_per_page = 25
    save_on_top = True

    fieldsets = (
        ('Встреча', {
            'fields': ('event', 'user', 'date', 'time'),
        }),
        ('Состояние', {
            'fields': ('status', 'details'),
        }),
    )

    @admin.display(description='Статус', ordering='status')
    def status_badge(self, obj):
        """Выводит статус встречи цветным бейджем."""
        color, background = self.STATUS_STYLES.get(obj.status, ('#555555', '#f2f2f2'))
        return format_html(
            '<span style="display:inline-block;padding:2px 8px;border-radius:10px;'
            'color:{};background:{};font-weight:600;white-space:nowrap;">{}</span>',
            color,
            background,
            obj.get_status_display(),
        )

    @admin.display(description='Детали')
    def details_preview(self, obj):
        """Показывает начало описания встречи в списке."""
        if not obj.details:
            return '—'
        return obj.details if len(obj.details) <= 60 else f'{obj.details[:60]}…'


admin.site.register(Event)

admin.site.register(BotStatistics)

admin.site.register(TelegramUser)

admin.site.register(UserDailyEntry)
