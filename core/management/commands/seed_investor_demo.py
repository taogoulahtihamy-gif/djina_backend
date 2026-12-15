import os
from decimal import Decimal
from core.models import WalletTransaction
from core.services.wallet_service import get_or_create_driver_wallet, credit_wallet
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from core.models import AdminProfile, Course, Customer, CustomUser, Driver, Payment, Tariff, Vehicle

class Command(BaseCommand):
    @transaction.atomic
    def handle(self, *args, **options):
        if os.environ.get("DJANGO_SETTINGS_MODULE") != "transport_platform.demo_settings":
            raise CommandError("Demo settings required")
        def user(kind, label, phone):
            email = {"admin": "admin@gmail.com", "customer": "client@gmail.com", "driver": "chauffeur@gmail.com"}[kind]
            old = CustomUser.objects.filter(email=f"{kind}@demo.example.invalid", phone=phone).first()
            if old:
                if CustomUser.objects.filter(email=email).exclude(pk=old.pk).exists():
                    raise CommandError("Demo email collision")
                old.email = email
                old.save(update_fields=["email"])
            u, new = CustomUser.objects.get_or_create(email=email,
                defaults=dict(phone=phone, first_name=label, last_name="Démo", user_type=kind,
                              is_staff=kind=="admin", phone_verified=True))
            password = os.environ.get({"admin": "DEMO_LOGIN_PASSWORD", "customer": "DEMO_CLIENT_PASSWORD", "driver": "DEMO_DRIVER_PASSWORD"}[kind])
            if password:
                if not u.check_password(password):
                    u.set_password(password)
                    u.save(update_fields=["password"])
            elif new:
                u.set_unusable_password()
                u.save(update_fields=["password"])
            return u
        admin=user("admin", "Investisseur", "+000000000001")
        AdminProfile.objects.get_or_create(user=admin, defaults={"type_of":"simple"})
        client,_=Customer.objects.get_or_create(user=user("customer","Client","+000000000002"))
        driver,_=Driver.objects.get_or_create(user=user("driver","Chauffeur","+000000000003"))
        wallet = get_or_create_driver_wallet(driver)
        if not WalletTransaction.objects.filter(idempotency_key="investor-demo-initial-credit-v1").exists():
            credit_wallet(wallet=wallet, amount=Decimal("50000.00"),
                transaction_type=WalletTransaction.Type.ADJUSTMENT,
                idempotency_key="investor-demo-initial-credit-v1",
                metadata={"demo": True, "note": "Fictitious demonstration funds"})
        vehicle,_=Vehicle.objects.get_or_create(license_plate="DEMO-001", defaults={"type":"car","model":"Corolla","driver":driver})
        for tier,base,km,floor in [("economy",500,500,1000),("confort",750,650,1500),("confort_plus",1000,800,2000)]:
            Tariff.objects.get_or_create(service_tier=tier, defaults={"base_fare":base,"price_per_km":km,"min_price":floor})
        ride,_=Course.objects.get_or_create(customer=client,driver=driver,starting_landmark="Moursal (démo)",defaults={
            "vehicle":vehicle,"departure_latitude":12.09,"departure_longitude":15.06,"destination_latitude":12.12,
            "destination_longitude":15.05,"arrival_landmark":"Centre-ville","status":"completed","completed_at":timezone.now(),
            "distance_km":4.6,"initial_price":2800,"final_price":2800})
        Payment.objects.get_or_create(course=ride, defaults={"final_amount":2800,"payment_mode":"cash","status":"paid","paid_at":timezone.now()})
