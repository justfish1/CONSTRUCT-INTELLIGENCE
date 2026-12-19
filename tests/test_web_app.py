import unittest
from fastapi.testclient import TestClient
from construct_intelligence.api import app

class WebAppTests(unittest.TestCase):
    def test_dashboard_is_served(self):
        response = TestClient(app).get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('CONSTRUCT INTELLIGENCE', response.text)
        self.assertIn('/app.js', response.text)
        self.assertIn('milestoneForm', response.text)
        self.assertIn('Schedule & progress', response.text)
        self.assertIn('csvImportForm', response.text)
        self.assertIn('csvMappingFields', response.text)
        self.assertIn('mfaChallengeForm', response.text)
        self.assertIn('mfaConfirmForm', response.text)
        self.assertIn('Approve and post data', response.text)
        self.assertIn('portfolioSchedulePanel', response.text)
        self.assertIn('portfolioScheduleDate', response.text)


    def test_full_dashboard_api_workflow(self):
        client = TestClient(app)
        created = client.post('/v1/organizations', json={
            'name': 'Dashboard Test Org', 'owner_email': f'dashboard-{__import__('uuid').uuid4().hex[:8]}@example.test',
            'owner_password': 'StrongPassword123!'
        })
        self.assertEqual(created.status_code, 200)
        org_id = created.json()['organization']['id']
        login = client.post('/v1/auth/login', json={
            'email': created.json()['user']['email'], 'password': 'StrongPassword123!'
        })
        self.assertEqual(login.status_code, 200)
        headers = {'Authorization': 'Bearer ' + login.json()['access_token']}
        project = client.post(f'/v1/organizations/{org_id}/projects', headers=headers, json={
            'code': 'DASH-01', 'name': 'Dashboard Pilot', 'currency': 'EGP', 'approved_budget': '1000000'
        })
        self.assertEqual(project.status_code, 200)
        project_id = project.json()['id']
        entry = client.post(f'/v1/projects/{project_id}/cost-entries', headers=headers, json={
            'entry_type': 'actual', 'amount': '125000', 'reference': 'Invoice-001'
        })
        self.assertEqual(entry.status_code, 200)
        summary = client.get(f'/v1/organizations/{org_id}/portfolio-summary', headers=headers)
        self.assertEqual(summary.status_code, 200)
        self.assertEqual(summary.json()['projects'][0]['actual_cost'], '125000')
        self.assertEqual(summary.json()['currencies']['EGP']['project_count'], 1)

    def test_security_headers_are_present(self):
        response = TestClient(app).post('/v1/earned-value', json={'planned_value':'1','earned_value':'1','actual_cost':'1'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get('X-Content-Type-Options'), 'nosniff')
        self.assertEqual(response.headers.get('X-Frame-Options'), 'DENY')
        self.assertIn("default-src 'self'", response.headers.get('Content-Security-Policy', ''))
        self.assertEqual(response.headers.get('Cache-Control'), 'no-store')

    def test_dashboard_script_is_served(self):
        response = TestClient(app).get('/app.js')
        self.assertEqual(response.status_code, 200)
        self.assertIn('/v1/organizations/', response.text)
        self.assertIn('sessionStorage', response.text)
        self.assertIn('/imports/cost-csv', response.text)
        self.assertIn('importFields', response.text)
        self.assertIn('/approve', response.text)
        self.assertIn('portfolio-schedule-summary', response.text)
        self.assertIn('/v1/auth/mfa/challenge', response.text)
        self.assertIn('/v1/auth/mfa/enroll', response.text)

if __name__ == '__main__':
    unittest.main()
