from django.urls import path
from . import views

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="notification-list"),
    path("unread-count/", views.UnreadNotificationCountView.as_view(), name="notification-unread-count"),
    path("<int:notification_id>/read/", views.MarkNotificationAsReadView.as_view(), name="notification-mark-read"),
    path("read-all/", views.MarkAllNotificationsReadView.as_view(), name="notification-mark-all-read"),
]
