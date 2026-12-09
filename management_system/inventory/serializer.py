from django.db import transaction
from rest_framework import serializers
from . import models


class CutomUserSerializer(serializers.ModelSerializer):
    is_admin = serializers.BooleanField(read_only=True)

    class Meta:
        model = models.CustomUser
        fields = ['id', 'email', 'username', 'first_name', 'last_name', 'Phone',
                  'role', 'is_admin', 'is_active', 'date_joined']
        read_only_fields = ['id', 'is_admin', 'date_joined']


class UserRegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=6)
    username = serializers.CharField(required=False, allow_blank=True)

    class Meta:
        model = models.CustomUser
        fields = ['id', 'username', 'email', 'password', 'first_name', 'last_name', 'Phone', 'role']
        read_only_fields = ['id']

    def validate_username(self, value):
        if value and models.CustomUser.objects.filter(username=value).exists():
            raise serializers.ValidationError("A user with that username already exists.")
        return value

    def create(self, validated_data):
        password = validated_data.pop('password')
        # username is still a unique column on AbstractUser; fall back to the email.
        if not validated_data.get('username'):
            validated_data['username'] = validated_data['email']
        user = models.CustomUser(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop('password', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class UserProfileSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source='user.email', read_only=True)
    first_name = serializers.CharField(source='user.first_name', required=False, allow_blank=True)
    last_name = serializers.CharField(source='user.last_name', required=False, allow_blank=True)
    phone = serializers.CharField(source='user.Phone', required=False, allow_blank=True, allow_null=True)
    role = serializers.CharField(source='user.role', read_only=True)

    class Meta:
        model = models.UserProfile
        fields = ['id', 'user', 'email', 'first_name', 'last_name', 'phone', 'role',
                  'address', 'city', 'created_at']
        read_only_fields = ['id', 'user', 'created_at']

    def validate_phone(self, value):
        if value and len(value) < 11:
            raise serializers.ValidationError("Phone number must contain at least 11 characters.")
        return value

    def update(self, instance, validated_data):
        user_data = validated_data.pop('user', {})
        for attr, value in user_data.items():
            setattr(instance.user, attr, value)
        if user_data:
            instance.user.save()
        return super().update(instance, validated_data)


class CustomerCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = models.CustomerCategory
        fields = '__all__'


class CustomerSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default=None)

    class Meta:
        model = models.Customer
        fields = ['id', 'name', 'email', 'phone', 'address', 'category', 'category_name', 'created_at']

    def validate_phone(self, value):
        if len(value) < 11:
            raise serializers.ValidationError("Invalid phone number.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True, default=None)

    class Meta:
        model = models.Product
        fields = '__all__'

    def validate_price(self, value):
        if value <= 0:
            raise serializers.ValidationError("Price must be greater than 0.")
        return value

    def validate_stock(self, value):
        if value is not None and value < 0:
            raise serializers.ValidationError("Stock cannot be negative.")
        return value


class InvoiceSerializer(serializers.ModelSerializer):
    # Price defaults to the product's price when not sent.
    price = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
    customer_name = serializers.CharField(source='customer.name', read_only=True, default=None)
    product_name = serializers.CharField(source='product.name', read_only=True, default=None)
    created_by_email = serializers.EmailField(source='created_by.email', read_only=True)

    class Meta:
        model = models.Invoice
        fields = ['id', 'customer', 'customer_name', 'product', 'product_name', 'quantity',
                  'price', 'total_price', 'created_by', 'created_by_email', 'created_at']
        read_only_fields = ['id', 'total_price', 'created_by', 'created_at']
        extra_kwargs = {'product': {'required': True, 'allow_null': False}}

    def validate_quantity(self, value):
        if value <= 0:
            raise serializers.ValidationError("Quantity must be greater than 0.")
        return value

    def validate_price(self, value):
        if value is not None and value <= 0:
            raise serializers.ValidationError("Price must be greater than 0.")
        return value

    def validate(self, attrs):
        instance = self.instance
        product = attrs.get('product', instance.product if instance else None)
        quantity = attrs.get('quantity', instance.quantity if instance else None)

        if product and quantity:
            available = product.stock or 0
            # When editing, the invoice's current quantity goes back to stock first.
            if instance and instance.product_id == product.id:
                available += instance.quantity
            if available < quantity:
                raise serializers.ValidationError(
                    {'quantity': f'Not enough stock. Only {available} available.'})
        if product and not attrs.get('price') and not instance:
            attrs['price'] = product.price
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        product = validated_data['product']
        validated_data['total_price'] = validated_data['quantity'] * validated_data['price']
        invoice = models.Invoice.objects.create(**validated_data)
        product.stock = (product.stock or 0) - validated_data['quantity']
        product.save()
        return invoice

    @transaction.atomic
    def update(self, instance, validated_data):
        # Give the old quantity back to the old product, then take the new one.
        if instance.product:
            instance.product.stock = (instance.product.stock or 0) + instance.quantity
            instance.product.save()
        invoice = super().update(instance, validated_data)
        invoice.total_price = invoice.quantity * invoice.price
        invoice.save()
        if invoice.product:
            invoice.product.refresh_from_db()
            invoice.product.stock = (invoice.product.stock or 0) - invoice.quantity
            invoice.product.save()
        return invoice
