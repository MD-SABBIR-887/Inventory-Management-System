from django.db import transaction
from django.db.models import Sum
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import (CustomUser,UserProfile,CustomerCategory,Customer,Product,Invoice)
from .serializer import (CutomUserSerializer,UserRegistrationSerializer,UserProfileSerializer,CustomerCategorySerializer,CustomerSerializer,ProductSerializer,InvoiceSerializer)
from .permissions import (IsAdmin,IsUsers)


class RegisterView(APIView):
    permission_classes = [IsAdmin]
    def get(self, request):
        users = CustomUser.objects.order_by('id')
        serializer = CutomUserSerializer(users, many=True)
        return Response(serializer.data)

    def post (self, request):
        serializer = UserRegistrationSerializer(data = request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response (CutomUserSerializer(user).data, status=status.HTTP_201_CREATED)


class MeView(APIView):
    """The logged-in user."""
    permission_classes = [IsAuthenticated]
    def get(self, request):
        return Response(CutomUserSerializer(request.user).data)


class ProfileView(APIView):
    """The logged-in user's own profile (created on first access)."""
    permission_classes = [IsUsers]

    def get_object(self, request):
        profile, _ = UserProfile.objects.get_or_create(user=request.user)
        return profile

    def get(self, request):
        return Response(UserProfileSerializer(self.get_object(request)).data)

    def put(self, request):
        return self._update(request, partial=False)

    def patch(self, request):
        return self._update(request, partial=True)

    def _update(self, request, partial):
        serializer = UserProfileSerializer(self.get_object(request), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    def delete(self, request):
        self.get_object(request).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

class CustomerCategoryViewSet(viewsets.ModelViewSet):
    permission_classes = [IsUsers]
    queryset = CustomerCategory.objects.order_by('name')
    serializer_class = CustomerCategorySerializer

class CustomerViewSet(viewsets.ModelViewSet):
    permission_classes = [IsUsers]
    queryset = Customer.objects.select_related('category').order_by('-created_at')
    serializer_class = CustomerSerializer

class ProductViewSet(viewsets.ModelViewSet):
    permission_classes = [IsUsers]
    queryset = Product.objects.select_related('category').order_by('name')
    serializer_class = ProductSerializer

class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.select_related('customer','product','created_by').order_by('-created_at')
    serializer_class = InvoiceSerializer
    permission_classes = [IsUsers]
    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @transaction.atomic
    def perform_destroy(self, instance):
        # Deleting an invoice returns its quantity to stock.
        if instance.product:
            instance.product.stock = (instance.product.stock or 0) + instance.quantity
            instance.product.save()
        instance.delete()

class InvoiceReportView(APIView):
    permission_classes = [IsUsers]
    def get(self, request):
        total_invoices = Invoice.objects.count()
        total_sales = Invoice.objects.aggregate(total=Sum('total_price'))['total'] or 0
        total_products_sold = Invoice.objects.aggregate(total=Sum('quantity'))['total'] or 0
        return Response({
            'total_invoices': total_invoices,
            'total_sales': total_sales,
            'total_products_sold': total_products_sold,
        })
