from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import NotificationSerializer

TAILLE_CLOCHE = 20


def _non_lues(utilisateur):
    return utilisateur.notifications.filter(lu=False).count()


class NotificationListView(APIView):
    """GET /api/notifications/ : les 20 dernières notifications et le compteur de non lues."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        notifications = request.user.notifications.all()
        return Response({'non_lues': _non_lues(request.user),
                         'notifications': NotificationSerializer(notifications[:TAILLE_CLOCHE], many=True).data})


class NotificationLueView(APIView):
    """POST /api/notifications/<id>/lue/ : marque une notification comme lue (la sienne seulement)."""
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        notification = get_object_or_404(request.user.notifications, pk=pk)
        if not notification.lu:
            notification.lu = True
            notification.save(update_fields=['lu'])
        # La cloche recharge sa liste après l'appel : seul le compteur est utile ici
        return Response({'non_lues': _non_lues(request.user)})


class NotificationsLuesView(APIView):
    """POST /api/notifications/tout-lu/ : vide le compteur de la cloche."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        request.user.notifications.filter(lu=False).update(lu=True)
        return Response({'non_lues': 0})
