# coding=utf-8
from django.test import TestCase

from apps.common.models import CodeSequence, PersonalInfo
from apps.members.models import MemberModel


class AutoCodeModelTestCase(TestCase):
    def _create_personal_info(self, phone="21234567"):
        return PersonalInfo.objects.create(
            name="Somphone",
            surname="Sihavong",
            phone_number=phone,
        )

    def test_member_code_is_generated_on_save(self):
        member = MemberModel.objects.create(
            member=self._create_personal_info(),
        )

        self.assertEqual(member.code, "MBR-000001")

    def test_member_codes_increment_and_are_unique(self):
        first = MemberModel.objects.create(
            member=self._create_personal_info("21234567"),
        )
        second = MemberModel.objects.create(
            member=self._create_personal_info("21234568"),
        )

        self.assertEqual(first.code, "MBR-000001")
        self.assertEqual(second.code, "MBR-000002")

        sequence = CodeSequence.objects.get(
            key=MemberModel.get_code_sequence_key()
        )
        self.assertEqual(sequence.last_number, 2)

    def test_existing_code_is_preserved(self):
        member = MemberModel.objects.create(
            member=self._create_personal_info(),
            code="CUSTOM-001",
        )

        self.assertEqual(member.code, "CUSTOM-001")
        self.assertFalse(
            CodeSequence.objects.filter(
                key=MemberModel.get_code_sequence_key()
            ).exists()
        )

    def test_prefix_and_format_can_be_configured_per_model(self):
        original_prefix = MemberModel.CODE_PREFIX
        original_digits = MemberModel.CODE_DIGITS
        original_separator = MemberModel.CODE_SEPARATOR
        try:
            MemberModel.CODE_PREFIX = "MEM"
            MemberModel.CODE_DIGITS = 4
            MemberModel.CODE_SEPARATOR = "/"

            member = MemberModel.objects.create(
                member=self._create_personal_info(),
            )

            self.assertEqual(member.code, "MEM/0001")
        finally:
            MemberModel.CODE_PREFIX = original_prefix
            MemberModel.CODE_DIGITS = original_digits
            MemberModel.CODE_SEPARATOR = original_separator
