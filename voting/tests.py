from django.test import TestCase
from django.utils import timezone
from datetime import timedelta
from .models import ElectionSession, VoteToken, CustomUser, VoterMaster, VoterProfile, CandidateProfile, AnonymousVote

class VoteTokenExpirationTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Uji Coba Expiry",
            status="voting",
            token_expiry_minutes=2
        )
        self.token = VoteToken.objects.create(
            election_session=self.session,
            code="TEST1234",
            is_distributed=False,
            is_used=False
        )

    def test_newly_generated_token_is_invalid_before_distribution(self):
        # A token that is generated but not distributed must be invalid
        self.assertFalse(self.token.is_valid())

    def test_distributed_token_is_valid_within_expiry_period(self):
        # Distribute token now
        self.token.is_distributed = True
        self.token.distributed_at = timezone.now()
        self.token.save()

        self.assertTrue(self.token.is_valid())

    def test_distributed_token_is_invalid_after_expiry_period(self):
        # Distribute token 3 minutes ago (expiry is 2 minutes)
        self.token.is_distributed = True
        self.token.distributed_at = timezone.now() - timedelta(minutes=3)
        self.token.save()

        self.assertFalse(self.token.is_valid())

    def test_used_token_is_invalid_even_if_not_expired(self):
        self.token.is_distributed = True
        self.token.distributed_at = timezone.now()
        self.token.is_used = True
        self.token.save()

        self.assertFalse(self.token.is_valid())

    def test_token_is_invalid_if_session_status_not_voting(self):
        self.token.is_distributed = True
        self.token.distributed_at = timezone.now()
        self.token.save()
        
        # Change session status
        self.session.status = "published"
        self.session.save()

        self.assertFalse(self.token.is_valid())


class UjiWajahViewTest(TestCase):
    def setUp(self):
        # Create user with committee role
        self.user = CustomUser.objects.create_user(
            username="panitia_test",
            password="password123",
            role="committee"
        )
        self.session = ElectionSession.objects.create(
            nama="Pemilu Uji Coba",
            status="voting"
        )
        self.voter_master_with_face = VoterMaster.objects.create(
            nomor_identitas="123456789",
            nama_lengkap="Voter Wajah",
            face_descriptor="[0.1, 0.2]"
        )
        self.voter_profile_with_face = VoterProfile.objects.create(
            election_session=self.session,
            voter=self.voter_master_with_face,
            status_pemilih="registered"
        )
        self.voter_master_no_face = VoterMaster.objects.create(
            nomor_identitas="987654321",
            nama_lengkap="Voter No Wajah",
            face_descriptor=""
        )
        self.voter_profile_no_face = VoterProfile.objects.create(
            election_session=self.session,
            voter=self.voter_master_no_face,
            status_pemilih="registered"
        )

    def test_uji_wajah_view_accessible_with_registered_face(self):
        self.client.login(username="panitia_test", password="password123")
        response = self.client.get(f"/committee/presence/{self.voter_profile_with_face.id}/verify/?test=true")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Uji Coba Verifikasi Wajah")

    def test_uji_wajah_view_redirects_if_no_registered_face(self):
        self.client.login(username="panitia_test", password="password123")
        response = self.client.get(f"/committee/presence/{self.voter_profile_no_face.id}/verify/?test=true")
        self.assertEqual(response.status_code, 302) # redirects to dashboard
        
    def test_uji_wajah_view_ignores_registered_status_limit(self):
        # Voter already voted, but is_test=true should still allow testing face
        self.voter_profile_with_face.status_pemilih = "voted"
        self.voter_profile_with_face.save()

        self.client.login(username="panitia_test", password="password123")
        response = self.client.get(f"/committee/presence/{self.voter_profile_with_face.id}/verify/?test=true")
        self.assertEqual(response.status_code, 200)


class ResultsProtectionTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="panitia_test",
            password="password123",
            role="committee"
        )
        self.session = ElectionSession.objects.create(
            nama="Pemilu Proteksi Hasil",
            status="voting"
        )

    def test_committee_dashboard_redirects_results_tab_if_voting(self):
        self.client.login(username="panitia_test", password="password123")
        response = self.client.get("/committee/?tab=results")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'voters')

    def test_results_view_accessible_if_voting(self):
        response = self.client.get("/results/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['chart_votes'], [])

    def test_api_integrity_stats_allowed_if_voting(self):
        response = self.client.get("/api/integrity-stats/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['votes_sequence'], [])

class AuditTrailTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="panitia_test",
            password="password123",
            role="committee"
        )
        self.booth_user = CustomUser.objects.create_user(
            username="booth_test",
            password="password123",
            role="booth_user"
        )
        self.session = ElectionSession.objects.create(
            nama="Pemilu Audit Trail",
            status="voting"
        )
        self.candidate = CandidateProfile.objects.create(
            election_session=self.session,
            nomor_urut=1,
            nama_lengkap="Kandidat Pilihan Utama"
        )
        self.token = VoteToken.objects.create(
            election_session=self.session,
            code="AUDIT999",
            is_distributed=True,
            distributed_at=timezone.now(),
            is_used=False
        )

    def test_anonymous_vote_stores_token_relation_correctly(self):
        # Simulate booth vote
        session = self.client.session
        session['voting_token'] = "AUDIT999"
        session.save()

        self.client.login(username="booth_test", password="password123")
        response = self.client.post("/booth/vote/", {
            "candidate_id": self.candidate.id
        })
        self.assertEqual(response.status_code, 200) # Success template

        # Check in DB
        vote = AnonymousVote.objects.get(election_session=self.session)
        self.assertEqual(vote.vote_token, self.token)
        self.assertEqual(vote.candidate, self.candidate)
        
        # Verify token is invalidated
        self.token.refresh_from_db()
        self.assertTrue(self.token.is_used)

    def test_audit_trail_rendered_on_results_when_published(self):
        # Create vote and publish session
        AnonymousVote.objects.create(
            election_session=self.session,
            candidate=self.candidate,
            vote_token=self.token
        )
        self.session.status = "published"
        self.session.save()

        # View results page
        response = self.client.get("/results/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AUDIT999")
        self.assertContains(response, "Kandidat Pilihan Utama")

        # View dashboard results tab
        self.client.login(username="panitia_test", password="password123")
        response = self.client.get("/committee/?tab=results")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "AUDIT999")
        self.assertContains(response, "Kandidat Pilihan Utama")

    def test_expired_tokens_count_correctly(self):
        # Create an expired token (timed out)
        VoteToken.objects.create(
            election_session=self.session,
            code="TIMEOUT888",
            is_distributed=True,
            distributed_at=timezone.now() - timedelta(minutes=5),
            is_used=False
        )
        self.session.token_expiry_minutes = 2
        self.session.save()

        self.session.status = "published"
        self.session.save()

        response = self.client.get("/results/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['expired_tokens_count'], 2)

    def test_zero_expiry_minutes_never_expires(self):
        # Setting token_expiry_minutes = 0
        self.session.token_expiry_minutes = 0
        self.session.save()

        # Create a token distributed long ago
        token = VoteToken.objects.create(
            election_session=self.session,
            code="ZEROEXP",
            is_distributed=True,
            distributed_at=timezone.now() - timedelta(hours=10),
            is_used=False
        )

        # It must still be valid
        self.assertTrue(token.is_valid())

        # Expired tokens count should be 0
        response = self.client.get("/results/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['expired_tokens_count'], 0)


from sipoting.context_processors import local_ip

class LocalIPContextProcessorTest(TestCase):
    def test_local_ip_in_context(self):
        response = self.client.get("/")
        self.assertIn('local_ip', response.context)
        self.assertIsNotNone(response.context['local_ip'])
        self.assertIsInstance(response.context['local_ip'], str)
        # Check that it is rendered in the footer
        self.assertContains(response, 'class="footer-ip"')
        self.assertContains(response, response.context['local_ip'])


class PrintTokensPaginationTest(TestCase):
    def setUp(self):
        self.user = CustomUser.objects.create_user(
            username="panitia_print_test",
            password="password123",
            role="committee"
        )
        self.session = ElectionSession.objects.create(
            nama="Pemilu Cetak",
            status="voting"
        )
        for i in range(10):
            VoteToken.objects.create(
                election_session=self.session,
                code=f"TOKEN{i:03d}"
            )

    def test_print_tokens_chunked_by_four(self):
        self.client.login(username="panitia_print_test", password="password123")
        response = self.client.get("/committee/session/print-tokens/")
        self.assertEqual(response.status_code, 200)
        self.assertIn('token_chunks', response.context)
        
        chunks = response.context['token_chunks']
        self.assertEqual(len(chunks), 3)
        self.assertEqual(len(chunks[0]), 4)
        self.assertEqual(len(chunks[1]), 4)
        self.assertEqual(len(chunks[2]), 2)
        self.assertContains(response, 'class="page-container"', count=3)


class RoleSegregationTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Peran",
            status="voting"
        )
        self.reg_user = CustomUser.objects.create_user(
            username="petugas_reg",
            password="password123",
            role="registration_officer"
        )
        self.token_user = CustomUser.objects.create_user(
            username="petugas_token",
            password="password123",
            role="token_officer"
        )
        self.voter_master = VoterMaster.objects.create(
            nomor_identitas="11112222",
            nama_lengkap="Pemilih Uji"
        )
        self.voter = VoterProfile.objects.create(
            election_session=self.session,
            voter=self.voter_master,
            status_pemilih="registered"
        )

    def test_registration_officer_can_access_dashboard_and_restricted_tabs(self):
        self.client.login(username="petugas_reg", password="password123")
        response = self.client.get("/committee/?tab=voters")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'voters')

        # Try to access token tab (should fallback to voters tab on backend)
        response = self.client.get("/committee/?tab=token")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'voters')

        # Try to access forbidden action (e.g. generate mass tokens) -> should raise 403 Forbidden
        response = self.client.post("/committee/session/generate-tokens/")
        self.assertEqual(response.status_code, 403)

    def test_token_officer_can_access_dashboard_and_restricted_tabs(self):
        self.client.login(username="petugas_token", password="password123")
        response = self.client.get("/committee/?tab=token")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'token')

        # Try to access DPT tab (should fallback to token tab on backend)
        response = self.client.get("/committee/?tab=voters")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['active_tab'], 'token')

        # Try to access forbidden action (e.g. verify presence) -> should raise 403 Forbidden
        response = self.client.get(f"/committee/presence/{self.voter.id}/verify/")
        self.assertEqual(response.status_code, 403)

    def test_booth_user_only_booth_access(self):
        # Create booth user
        booth_user = CustomUser.objects.create_user(
            username="petugas_bilik",
            password="password123",
            role="booth_user"
        )
        self.client.login(username="petugas_bilik", password="password123")
        
        # Test login redirect or direct access to booth
        response = self.client.get("/booth/")
        self.assertEqual(response.status_code, 200)
        
        # Try to access committee dashboard -> should raise 403 Forbidden
        response = self.client.get("/committee/")
        self.assertEqual(response.status_code, 403)


class SuperAdminDeregisterTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Super Admin",
            status="voting"
        )
        self.super_user = CustomUser.objects.create_superuser(
            username="superadmin",
            password="password123",
            email="super@sipoting.local"
        )
        self.normal_user = CustomUser.objects.create_user(
            username="panitia_biasa",
            password="password123",
            role="committee"
        )
        self.voter_master = VoterMaster.objects.create(
            nomor_identitas="99998888",
            nama_lengkap="Pemilih Dereg"
        )
        self.voter = VoterProfile.objects.create(
            election_session=self.session,
            voter=self.voter_master,
            status_pemilih="present"
        )

    def test_normal_user_cannot_deregister(self):
        self.client.login(username="panitia_biasa", password="password123")
        response = self.client.get(f"/committee/voter/{self.voter.id}/super-deregister/")
        self.assertEqual(response.status_code, 403)
        self.voter.refresh_from_db()
        self.assertEqual(self.voter.status_pemilih, "present")

    def test_super_admin_can_deregister(self):
        self.client.login(username="superadmin", password="password123")
        response = self.client.get(f"/committee/voter/{self.voter.id}/super-deregister/")
        self.assertRedirects(response, "/committee/?tab=presence")
        self.voter.refresh_from_db()
        self.assertEqual(self.voter.status_pemilih, "registered")


class VoterPresenceSortingTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Urutan Kehadiran",
            status="voting"
        )
        self.token_user = CustomUser.objects.create_user(
            username="petugas_token",
            password="password123",
            role="token_officer"
        )
        self.v1 = VoterMaster.objects.create(nomor_identitas="100", nama_lengkap="Zelda")
        self.v2 = VoterMaster.objects.create(nomor_identitas="200", nama_lengkap="Alisa")
        self.v3 = VoterMaster.objects.create(nomor_identitas="300", nama_lengkap="Mona")
        
        self.p1 = VoterProfile.objects.create(election_session=self.session, voter=self.v1, status_pemilih="registered")
        self.p2 = VoterProfile.objects.create(election_session=self.session, voter=self.v2, status_pemilih="registered")
        self.p3 = VoterProfile.objects.create(election_session=self.session, voter=self.v3, status_pemilih="registered")

    def test_sorting_by_attendance_time(self):
        from django.utils import timezone
        
        self.p3.status_pemilih = "present"
        self.p3.presence_registered_at = timezone.now() - timedelta(minutes=10)
        self.p3.save()
        
        self.p1.status_pemilih = "present"
        self.p1.presence_registered_at = timezone.now() - timedelta(minutes=5)
        self.p1.save()
        
        self.p2.status_pemilih = "present"
        self.p2.presence_registered_at = timezone.now()
        self.p2.save()
        
        self.client.login(username="petugas_token", password="password123")
        response = self.client.get("/committee/?tab=token")
        self.assertEqual(response.status_code, 200)
        present_list = list(response.context['present_voters'])
        self.assertEqual(present_list[0].id, self.p3.id)
        self.assertEqual(present_list[1].id, self.p1.id)
        self.assertEqual(present_list[2].id, self.p2.id)
        
        response_api = self.client.get("/api/present-voters/")
        self.assertEqual(response_api.status_code, 200)
        data = response_api.json()
        self.assertEqual(data['present_voters'][0]['id'], self.p3.id)
        self.assertEqual(data['present_voters'][1]['id'], self.p1.id)
        self.assertEqual(data['present_voters'][2]['id'], self.p2.id)


class TokenPoolSortingTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Token Pool",
            status="preparation"
        )
        self.user = CustomUser.objects.create_user(
            username="panitia_token",
            password="password123",
            role="committee"
        )
        self.t1 = VoteToken.objects.create(election_session=self.session, code="USED1", is_used=True)
        self.t2 = VoteToken.objects.create(election_session=self.session, code="ACTIVE1", is_used=False)
        self.t3 = VoteToken.objects.create(election_session=self.session, code="USED2", is_used=True)
        self.t4 = VoteToken.objects.create(election_session=self.session, code="ACTIVE2", is_used=False)

    def test_token_pool_sorting_used_last(self):
        self.client.login(username="panitia_token", password="password123")
        response = self.client.get("/committee/?tab=token_pool")
        self.assertEqual(response.status_code, 200)
        
        token_list = list(response.context['token_pool'])
        self.assertFalse(token_list[0].is_used)
        self.assertFalse(token_list[1].is_used)
        self.assertTrue(token_list[2].is_used)
        self.assertTrue(token_list[3].is_used)
        
        self.assertEqual(token_list[0].id, self.t2.id)
        self.assertEqual(token_list[1].id, self.t4.id)
        self.assertEqual(token_list[2].id, self.t1.id)
        self.assertEqual(token_list[3].id, self.t3.id)


class PrintActiveTokensOnlyTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Print Active Test",
            status="voting"
        )
        self.user = CustomUser.objects.create_user(
            username="panitia_print",
            password="password123",
            role="committee"
        )
        self.t1 = VoteToken.objects.create(election_session=self.session, code="T1", is_used=True)
        self.t2 = VoteToken.objects.create(election_session=self.session, code="T2", is_used=False)
        self.t3 = VoteToken.objects.create(election_session=self.session, code="T3", is_used=True)
        self.t4 = VoteToken.objects.create(election_session=self.session, code="T4", is_used=False)

    def test_print_all_tokens_active_only(self):
        self.client.login(username="panitia_print", password="password123")
        
        response = self.client.get("/committee/session/print-tokens/")
        self.assertEqual(response.status_code, 200)
        chunks = response.context['token_chunks']
        all_tokens = [tok for chunk in chunks for tok in chunk]
        self.assertEqual(len(all_tokens), 4)

        response_active = self.client.get("/committee/session/print-tokens/?active_only=true")
        self.assertEqual(response_active.status_code, 200)
        chunks_active = response_active.context['token_chunks']
        active_tokens = [tok for chunk in chunks_active for tok in chunk]
        self.assertEqual(len(active_tokens), 2)
        self.assertFalse(active_tokens[0].is_used)
        self.assertFalse(active_tokens[1].is_used)


class CancelTokenDistributionTest(TestCase):
    def setUp(self):
        self.session = ElectionSession.objects.create(
            nama="Pemilu Cancel Token Dist",
            status="voting"
        )
        self.authorized_user = CustomUser.objects.create_user(
            username="panitia_token",
            password="password123",
            role="token_officer"
        )
        self.unauthorized_user = CustomUser.objects.create_user(
            username="petugas_bilik",
            password="password123",
            role="booth_user"
        )
        from django.utils import timezone
        self.token = VoteToken.objects.create(
            election_session=self.session,
            code="ABCDE",
            is_distributed=True,
            distributed_at=timezone.now(),
            is_used=False
        )
        self.used_token = VoteToken.objects.create(
            election_session=self.session,
            code="VWXYZ",
            is_distributed=True,
            distributed_at=timezone.now(),
            is_used=True
        )

    def test_unauthorized_user_cannot_cancel(self):
        self.client.login(username="petugas_bilik", password="password123")
        response = self.client.post(f"/committee/token/{self.token.id}/cancel-distribution/")
        self.assertEqual(response.status_code, 403)
        self.token.refresh_from_db()
        self.assertTrue(self.token.is_distributed)
        self.assertIsNotNone(self.token.distributed_at)

    def test_authorized_user_can_cancel_undistributed_unused(self):
        self.client.login(username="panitia_token", password="password123")
        response = self.client.post(f"/committee/token/{self.token.id}/cancel-distribution/")
        self.assertRedirects(response, "/committee/?tab=token_pool")
        self.token.refresh_from_db()
        self.assertFalse(self.token.is_distributed)
        self.assertIsNone(self.token.distributed_at)

    def test_authorized_user_cannot_cancel_used_token(self):
        self.client.login(username="panitia_token", password="password123")
        response = self.client.post(f"/committee/token/{self.used_token.id}/cancel-distribution/")
        self.assertRedirects(response, "/committee/?tab=token_pool")
        self.used_token.refresh_from_db()
        self.assertTrue(self.used_token.is_distributed)





