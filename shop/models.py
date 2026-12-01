from decimal import Decimal
from django.db import models

from django.contrib.auth.models import User
from django.urls import reverse
import uuid

class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=100, unique=True)
    description = models.TextField(blank=True)

    class Meta:
        verbose_name_plural = 'categories'

    def __str__(self):
        return self.name

class Product(models.Model):
    SIZE_CHOICES = [
        ('XS', 'Extra Small'),
        ('S', 'Small'),
        ('M', 'Medium'),
        ('L', 'Large'),
        ('XL', 'Extra Large'),
        ('XXL', 'Double Extra Large'),
    ]

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    category = models.ForeignKey(Category, on_delete=models.CASCADE)
    image = models.ImageField(upload_to='products/')
    stock = models.PositiveIntegerField(default=0)
    printify_id = models.CharField(max_length=40, unique=True, null=True, blank=True)
    variants = models.JSONField(default=dict, blank=True)
    mockup_url = models.URLField(max_length=2000, blank=True)

    @property
    def image_url(self):
        return self.image.url if self.image else self.mockup_url

    @property
    def quantity_limit(self):
        return 99 if self.printify_id else self.stock

    available_sizes = models.CharField(max_length=100, default='S,M,L,XL')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse('shop:product_detail', args=[self.slug])

    def get_sizes_list(self):
        return [size.strip() for size in self.available_sizes.split(',')]

class Customer(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, null=True, blank=True)
    guest_email = models.EmailField(blank=True, null=True)  # For guest customers
    phone = models.CharField(max_length=15, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    postal_code = models.CharField(max_length=20, blank=True)
    country = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        # Show full name if available, otherwise username or guest email
        if self.user:
            if self.user.first_name and self.user.last_name:
                return f"{self.user.first_name} {self.user.last_name}"
            return self.user.username
        return f"Guest ({self.guest_email})"

    def is_guest(self):
        return self.user is None

class Order(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('refunded', 'Refunded'),
    ]

    customer = models.ForeignKey(Customer, on_delete=models.CASCADE)
    guest_email = models.EmailField(blank=True, null=True)  # Store guest email for confirmation
    order_lookup_token = models.CharField(max_length=100, unique=True, blank=True, null=True)  # For guest order tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    shipping_address = models.TextField()

    # Payment fields
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending')
    payment_intent_id = models.CharField(max_length=255, blank=True, null=True, unique=True)
    checkout_session_key = models.CharField(max_length=40, blank=True, default='')
    stripe_charge_id = models.CharField(max_length=255, blank=True, null=True)
    payment_method = models.CharField(max_length=50, default='card')

    # Shipping fields
    tracking_number = models.CharField(max_length=255, blank=True, null=True)
    tracking_url = models.URLField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        # Generate lookup token for guest orders
        if not self.order_lookup_token:
            self.order_lookup_token = str(uuid.uuid4())
        super().save(*args, **kwargs)

    def __str__(self):
        if self.customer.user:
            return f"Order #{self.id} - {self.customer.user.username}"
        return f"Order #{self.id} - Guest ({self.guest_email})"

    def is_guest_order(self):
        return self.customer.is_guest()

class OrderItem(models.Model):
    printify_variant_id = models.PositiveIntegerField(null=True, blank=True)
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    color = models.CharField(max_length=80, blank=True, default="")
    size = models.CharField(max_length=10)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.quantity}x {self.product.name} ({self.size})"

    def get_total_price(self):
        return self.quantity * self.price

class Cart(models.Model):
    session_key = models.CharField(max_length=40)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Cart {self.session_key}"

    def get_total_price(self):
        return sum(item.get_total_price() for item in self.items.all())

    def get_total_items(self):
        return sum(item.quantity for item in self.items.all())

class CartItem(models.Model):
    cart = models.ForeignKey(Cart, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    color = models.CharField(max_length=80, blank=True, default="")
    size = models.CharField(max_length=10)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ['cart', 'product', 'size', 'color']

    def __str__(self):
        return f"{self.quantity}x {self.product.name} ({self.size})"

    def get_total_price(self):
        return self.quantity * self.unit_price

    @property
    def unit_price(self):
        if self.product.printify_id:
            return Decimal(self.product.variants[self.size][self.color]["price"])
        return self.product.price
