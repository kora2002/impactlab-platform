from django.urls import path

from . import views

urlpatterns = [
    path('',                    views.NotificationListView.as_view(),  name='notifications'),
    path('tout-lu/',            views.NotificationsLuesView.as_view(), name='notifications_tout_lu'),
    path('<int:pk>/lue/',       views.NotificationLueView.as_view(),    name='notification_lue'),
]
