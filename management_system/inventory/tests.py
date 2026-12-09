from decimal import Decimal

from rest_framework.test import APITestCase

from inventory.models import CustomUser, Product


class ApiFlowTests(APITestCase):
    def setUp(self):
        self.admin = CustomUser.objects.create_superuser(
            email='admin@test.com', password='secret123', username='admin')
        self.staff = CustomUser.objects.create_user(
            email='staff@test.com', password='secret123', username='staff')

    def login(self, email):
        res = self.client.post('/api/login/', {'username': email, 'password': 'secret123'})
        self.assertEqual(res.status_code, 200, res.data)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {res.data['token']}")

    def test_login_and_me(self):
        self.login('admin@test.com')
        res = self.client.get('/api/me/')
        self.assertEqual(res.data['role'], 'admin')
        self.assertTrue(res.data['is_admin'])
        self.assertNotIn('password', res.data)

    def test_unauthenticated_is_rejected(self):
        self.assertEqual(self.client.get('/api/products/').status_code, 401)

    def test_only_admin_manages_users(self):
        self.login('staff@test.com')
        self.assertEqual(self.client.get('/api/register/').status_code, 403)
        self.login('admin@test.com')
        res = self.client.post('/api/register/', {
            'email': 'new@test.com', 'password': 'secret123', 'role': 'user'})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data['username'], 'new@test.com')

    def test_full_invoice_flow(self):
        self.login('staff@test.com')
        cat = self.client.post('/api/categories/', {'name': 'Retail'}).data
        cust = self.client.post('/api/customers/', {
            'name': 'Rahim', 'phone': '01700000000', 'category': cat['id']})
        self.assertEqual(cust.status_code, 201, cust.data)
        prod = self.client.post('/api/products/', {
            'name': 'Pen', 'price': '10.50', 'stock': 20, 'category': cat['id']})
        self.assertEqual(prod.status_code, 201, prod.data)
        self.assertEqual(prod.data['category_name'], 'Retail')

        # Price omitted -> product price is used.
        inv = self.client.post('/api/invoices/', {
            'customer': cust.data['id'], 'product': prod.data['id'], 'quantity': 4})
        self.assertEqual(inv.status_code, 201, inv.data)
        self.assertEqual(Decimal(inv.data['total_price']), Decimal('42.00'))
        self.assertEqual(inv.data['created_by_email'], 'staff@test.com')
        self.assertEqual(Product.objects.get(pk=prod.data['id']).stock, 16)

        too_many = self.client.post('/api/invoices/', {
            'product': prod.data['id'], 'quantity': 100})
        self.assertEqual(too_many.status_code, 400)

        upd = self.client.patch(f"/api/invoices/{inv.data['id']}/", {'quantity': 10})
        self.assertEqual(upd.status_code, 200, upd.data)
        self.assertEqual(Product.objects.get(pk=prod.data['id']).stock, 10)

        report = self.client.get('/api/reports/invoices/').data
        self.assertEqual(report['total_invoices'], 1)
        self.assertEqual(report['total_products_sold'], 10)
        self.assertEqual(Decimal(report['total_sales']), Decimal('105.00'))

        self.assertEqual(self.client.delete(f"/api/invoices/{inv.data['id']}/").status_code, 204)
        self.assertEqual(Product.objects.get(pk=prod.data['id']).stock, 20)

    def test_profile_get_and_update(self):
        self.login('staff@test.com')
        self.assertEqual(self.client.get('/api/profile/').status_code, 200)
        res = self.client.patch('/api/profile/', {
            'city': 'Dhaka', 'first_name': 'Sam', 'phone': '01711111111'})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data['city'], 'Dhaka')
        self.assertEqual(res.data['first_name'], 'Sam')
