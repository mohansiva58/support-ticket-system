from datetime import timedelta

from django.db.models import Count, Min, Q
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from . import llm
from .filters import TicketFilter
from .models import Ticket
from .serializers import ClassifyRequestSerializer, TicketSerializer


class TicketViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Ticket.objects.all()
    serializer_class = TicketSerializer
    filterset_class = TicketFilter
    pagination_class = None
    # PUT is intentionally not exposed; tickets are updated with PATCH.
    http_method_names = ["get", "post", "patch", "head", "options"]

    @action(detail=False, methods=["get"])
    def stats(self, request):
        # One aggregate query: every count is computed by the database.
        aggregates = Ticket.objects.aggregate(
            total=Count("id"),
            open=Count("id", filter=Q(status=Ticket.Status.OPEN)),
            first_created=Min("created_at"),
            **{
                f"priority_{value}": Count("id", filter=Q(priority=value))
                for value in Ticket.Priority.values
            },
            **{
                f"category_{value}": Count("id", filter=Q(category=value))
                for value in Ticket.Category.values
            },
        )

        total = aggregates["total"]
        avg_per_day = 0.0
        if total:
            # Days elapsed since the first ticket (inclusive of today, minimum 1).
            now = timezone.now()
            days = max((now - aggregates["first_created"]) / timedelta(days=1), 1)
            avg_per_day = round(total / days, 1)

        return Response(
            {
                "total_tickets": total,
                "open_tickets": aggregates["open"],
                "avg_tickets_per_day": avg_per_day,
                "priority_breakdown": {
                    value: aggregates[f"priority_{value}"]
                    for value in Ticket.Priority.values
                },
                "category_breakdown": {
                    value: aggregates[f"category_{value}"]
                    for value in Ticket.Category.values
                },
            }
        )

    @action(detail=False, methods=["post"])
    def classify(self, request):
        serializer = ClassifyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        suggestion = llm.classify_description(serializer.validated_data["description"])
        if suggestion is None:
            # LLM unavailable or unusable: not an error for the caller, the user
            # simply picks category/priority themselves.
            suggestion = {"suggested_category": None, "suggested_priority": None}
        return Response(suggestion, status=status.HTTP_200_OK)
