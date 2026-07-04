"""Serializers for appointments."""

from rest_framework import serializers

from doctors.models import Doctor

from .models import Appointment
from .utils import normalize_slot_time


class AppointmentDoctorSummarySerializer(serializers.ModelSerializer):
    """Trimmed doctor info embedded in an appointment (no extra API call needed)."""

    name = serializers.CharField(source="user.name", read_only=True)
    speciality = serializers.CharField(source="speciality.name", read_only=True)
    address = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()

    class Meta:
        model = Doctor
        fields = ["id", "name", "image", "speciality", "fees", "address"]

    def get_address(self, obj):
        return {"line1": obj.address_line1, "line2": obj.address_line2}

    def get_image(self, obj):
        if not obj.image:
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.image.url) if request else obj.image.url


class AppointmentPatientSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    image = serializers.SerializerMethodField()

    def get_image(self, obj):
        if not getattr(obj, "image", None):
            return None
        request = self.context.get("request")
        return request.build_absolute_uri(obj.image.url) if request else obj.image.url


class AppointmentSerializer(serializers.ModelSerializer):
    """Read representation with embedded doctor + patient summaries."""

    doctor = AppointmentDoctorSummarySerializer(read_only=True)
    patient = AppointmentPatientSummarySerializer(read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "doctor",
            "patient",
            "slot_date",
            "slot_time",
            "amount",
            "cancelled",
            "payment",
            "is_completed",
            "created_at",
        ]


class BookingSerializer(serializers.ModelSerializer):
    """Patient booking. `amount` is snapshotted from the doctor's current fee."""

    doctor = serializers.PrimaryKeyRelatedField(queryset=Doctor.objects.all())

    class Meta:
        model = Appointment
        fields = ["doctor", "slot_date", "slot_time"]
        # Drop DRF's auto-generated UniqueTogetherValidator so our own check
        # returns a clean, field-specific `slot_time` message instead of a
        # generic non_field_errors one. The DB constraint + IntegrityError
        # handler in the view still guard against race conditions.
        validators = []

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Scope the selectable doctors to the current tenant. Evaluated per
        # request (in tenant context), so a patient literally cannot reference
        # another hospital's doctor by id.
        self.fields["doctor"].queryset = Doctor.objects.all()

    def validate_slot_time(self, value):
        try:
            return normalize_slot_time(value)
        except ValueError as exc:
            raise serializers.ValidationError(str(exc))

    def validate(self, attrs):
        doctor = attrs["doctor"]
        tenant = self.context["request"].tenant
        # Defensive: even if the scoped queryset were bypassed, never allow a
        # cross-tenant doctor reference.
        if doctor.hospital_id != tenant.id:
            raise serializers.ValidationError(
                {"doctor": "This doctor does not belong to this hospital."}
            )
        if not doctor.available:
            raise serializers.ValidationError(
                {"doctor": "This doctor is not currently available for booking."}
            )
        # attrs["slot_time"] is already canonical from validate_slot_time.
        clash = Appointment.objects.filter(
            doctor=doctor,
            slot_date=attrs["slot_date"],
            slot_time=attrs["slot_time"],
            cancelled=False,
        ).exists()
        if clash:
            raise serializers.ValidationError(
                {"slot_time": "This slot is already booked. Please choose another time."}
            )
        return attrs

    def create(self, validated_data):
        doctor = validated_data["doctor"]
        request = self.context["request"]
        appointment = Appointment.objects.create(
            patient=request.user,
            hospital=request.tenant,  # forced from the resolved tenant
            amount=doctor.fees,
            **validated_data,
        )
        return appointment

    def to_representation(self, instance):
        return AppointmentSerializer(instance, context=self.context).data
