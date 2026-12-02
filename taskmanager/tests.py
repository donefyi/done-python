import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase
from django.utils import timezone

from taskmanager.views import development_report_api


class DevelopmentReportTests(SimpleTestCase):
    def test_counts_transitions_to_completed_statuses_without_attendance(self):
        event_time = timezone.make_aware(datetime(2026, 1, 15, 10))
        request = RequestFactory().get(
            '/taskmanager/api/development-report/',
            {'start_date': '2026-01-15', 'end_date': '2026-01-15'},
        )
        request.user = SimpleNamespace(pk=7, is_authenticated=True)

        events = [
            SimpleNamespace(
                user_id=7,
                dev_id=task_id,
                created_at=event_time,
                description=f'Task status changed from {old_status} to {new_status}.',
            )
            for task_id, old_status, new_status in [
                (12, 1, 2),
                (12, 1, 2),  # Duplicate completion for the same task and day.
                (13, 0, 3),
                (14, 1, 5),
                (15, 2, 5),  # Already completed before this reporting day.
                (16, 0, 1),
                (17, 1, 0),
            ]
        ]

        with (
            patch('taskmanager.views.MasterAdminTeamRole.objects.filter') as roles,
            patch('taskmanager.views.Users.objects.filter'),
            patch('taskmanager.views.Attendance.objects.filter') as attendance,
            patch('taskmanager.views.has_permission', return_value=True),
            patch('taskmanager.views.close_expired_attendance'),
            patch('taskmanager.views.get_task_active_intervals', return_value={}),
            patch(
                'taskmanager.views.DevelopmentActivityLog.objects.filter',
                return_value=events,
            ),
        ):
            roles.return_value.first.return_value = SimpleNamespace(role='DEVELOPER')
            attendance.return_value.values.return_value.distinct.return_value.count.return_value = 0
            response = development_report_api(request)

        self.assertEqual(response.status_code, 200)
        report = json.loads(response.content)
        self.assertEqual(report['kpis']['tasks_closed'], 3)
        self.assertEqual(len(report['rows']), 1)
        self.assertEqual(report['rows'][0]['tasks_completed'], 3)
