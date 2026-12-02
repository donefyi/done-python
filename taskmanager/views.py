import re
import os
import uuid
import json
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import Q, Count
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST
from datetime import datetime, timedelta,time
from accounts.models import Attendance,AttendanceBreak
from legacydb.models import Development, Users
from teamaccounts.views import has_permission
from collections import defaultdict
from django.conf import settings

from teamaccounts.models import MasterAdminTeamRole,MasterAdminPermission

from legacydb.models import (
    Development,
    DevelopmentImages,
    Users,
    WeeklyMeeting, 
    MeetingPoints
)

from taskmanager.models import (
    DevelopmentTaskTracking,
    DevelopmentComment,
    DevelopmentActivityLog,
)




# Category values used by the Create Item modal.
ITEM_CATEGORIES = {
    'instant': 'INSTANT',
    'development': 'DEVELOPMENT',
    'future': 'FUTURE',
    'ticket': 'BUG_FIXING',
}

# Accepted file extensions.
IMAGE_EXTENSIONS = {
    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.bmp'
}

VIDEO_EXTENSIONS = {
    '.mp4', '.mov', '.avi', '.mkv', '.webm', '.m4v'
}


def json_error(message, status=400):
    return JsonResponse({
        'success': False,
        'message': message
    }, status=status)


def is_super_admin(user):
    if not user.is_authenticated:
        return False

    try:
        return int(user.user_type) == 0
    except (TypeError, ValueError, AttributeError):
        return False


@login_required
@require_GET
def search_team_members(request):
    search = request.GET.get('q', '').strip()

    users = Users.objects.filter(
        user_type=0,
        active__gt=0
    )

    if search:
        users = users.filter(
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search) |
            Q(username__icontains=search)
        )

    users = users.order_by(
        'first_name',
        'last_name'
    )[:20]

    results = []

    for user in users:
        results.append({
            'id': user.pk,
            'name': f'{user.first_name} {user.last_name}'.strip(),
            'email': user.email,
            'user_type': getattr(user, 'user_type', None),
        })

    return JsonResponse({
        'status': True,
        'results': results
    })

@login_required
@require_POST
def create_item(request):
    """
    Create a Task Manager item.

    POST /taskmanager/api/create-item/

    FormData:
      category: instant | development | future | ticket
      title: item title
      description: optional description
      assigned: optional user ID
      images: multiple image files
      video: optional single video file
    """

    if not is_super_admin(request.user):
        return json_error('You do not have permission to create items.', 403)

    category = request.POST.get('category', '').strip().lower()
    title = request.POST.get('title', '').strip()
    description = request.POST.get('description', '').strip()
    assigned_id = request.POST.get('assigned', '').strip()

    # Validate category.
    if category not in ITEM_CATEGORIES:
        return json_error('Please select a valid category.')

    # The Page / Feature field is stored in development.title.
    if not title:
        return json_error('Please enter a title.')

    if len(title) > 250:
        return json_error('Title cannot exceed 250 characters.')

    # Validate assigned user, if supplied.
    assigned_user_id = None

    if assigned_id:
        try:
            assigned_user_id = int(assigned_id)
        except (TypeError, ValueError):
            return json_error('Invalid assigned user.')

        try:
            assigned_user = Users.objects.get(
                pk=assigned_user_id,
                user_type=0,
                active__gt=0
            )
        except Users.DoesNotExist:
            return json_error(
                'The selected user is invalid or inactive.'
            )

    images = request.FILES.getlist('images')
    video = request.FILES.get('video')

    # Validate screenshots.
    for uploaded_image in images:
        extension = os.path.splitext(uploaded_image.name)[1].lower()

        if extension not in IMAGE_EXTENSIONS:
            return json_error(
                f'Unsupported image file: {uploaded_image.name}'
            )

        if not (uploaded_image.content_type or '').startswith('image/'):
            return json_error(f'Invalid image file: {uploaded_image.name}')

    # Validate the optional video.
    if video:
        extension = os.path.splitext(video.name)[1].lower()

        if extension not in VIDEO_EXTENSIONS:
            return json_error('Unsupported video format.')

        if not (video.content_type or '').startswith('video/'):
           return json_error('Invalid video file.')

    uploaded_storage_keys = []

    try:
        with transaction.atomic():

            # Create the main task record.
            item = Development.objects.create(
                title=title,
                description=description or None,
                type=ITEM_CATEGORIES[category],
                image=None,
                video=None,
                status=0,             # Open / Not started
                is_published=0,
                user_id=request.user.pk,
                assigned=assigned_user_id,
                rank=None,
                is_deleted=0,
                created=timezone.now(),
                updated=None,
            )

            # Upload screenshots directly to the root of the Spaces bucket.
            image_records = []

            for uploaded_image in images:
                extension = os.path.splitext(uploaded_image.name)[1].lower()
                filename = f'{uuid.uuid4().hex}{extension}'

                # No folder prefix: file is stored in the bucket root.
                storage_key = default_storage.save(filename, uploaded_image)
                uploaded_storage_keys.append(storage_key)

                image_records.append(
                    DevelopmentImages(
                        dev_id=item.id,
                        image=storage_key,
                        created=timezone.now(),
                    )
                )

            if image_records:
                DevelopmentImages.objects.bulk_create(image_records)

                # Keep the first screenshot in the legacy development.image field.
                item.image = image_records[0].image

            # Upload the optional video to the bucket root.
            if video:
                extension = os.path.splitext(video.name)[1].lower()
                filename = f'{uuid.uuid4().hex}{extension}'

                video_key = default_storage.save(filename, video)
                uploaded_storage_keys.append(video_key)

                item.video = video_key

            item.save(update_fields=['image', 'video'])

            
            log_task_activity(
                dev_id=item.id,
                user_id=request.user.pk,
                action='TASK_CREATED',
                description=f'Task "{item.title}" was created.'
            )

            if item.assigned:
                log_task_activity(
                    dev_id=item.id,
                    user_id=request.user.pk,
                    action='TASK_ASSIGNED',
                    description=f'Task assigned to user ID {item.assigned}.'
                )


        return JsonResponse({
            'success': True,
            'message': 'Item created successfully.',
            'item': {
                'id': item.id,
                'title': item.title,
                'category': item.type,
                'status': item.status,
                'assigned': item.assigned,
                'image_count': len(images),
                'has_video': bool(video),
            }
        })

    except Exception as exc:
        # Remove uploaded files if the database operation fails.
        for storage_key in uploaded_storage_keys:
            try:
                default_storage.delete(storage_key)
            except Exception:
                pass

        return json_error(
            'Unable to create the item. Please check the server logs.',
            500
        )
    
@login_required
@require_GET
def task_detail(request, task_id):

    user_id = request.user.pk

    # Only allow access to tasks created by or assigned to this user
    task = get_object_or_404(
        Development.objects.filter(
            Q(user_id=user_id) | Q(assigned=user_id),
            is_deleted=0
        ),
        pk=task_id
    )

    creator = Users.objects.filter(pk=task.user_id).first()

    assigned_user = None
    if task.assigned:
        assigned_user = Users.objects.filter(
            pk=task.assigned
        ).first()

    def get_file_url(file_path):
        if not file_path:
            return None

        if file_path.startswith(('http://', 'https://')):
            return file_path

        return default_storage.url(file_path)

    images = DevelopmentImages.objects.filter(
        dev_id=task.pk
    ).order_by('id')

    image_urls = [
        get_file_url(image.image)
        for image in images
        if image.image
    ]

    # Fallback to the primary image if no image rows exist
    if not image_urls and task.image:
        image_urls.append(get_file_url(task.image))

    return JsonResponse({
        'status': True,
        'result': {
            'id': task.pk,
            'title': task.title,
            'description': task.description or '',
            'type': task.type,
            'status': task.status,
            'is_published': task.is_published,
            'created': timezone.localtime(task.created).strftime(
                '%d %b %Y, %I:%M %p'
            ),
            'created_by': (
                f'{creator.first_name} {creator.last_name}'.strip()
                if creator else 'Unknown'
            ),
            'assigned_to': (
                f'{assigned_user.first_name} {assigned_user.last_name}'.strip()
                if assigned_user else 'Not assigned'
            ),
            'images': image_urls,
            'video': get_file_url(task.video)
        }
    })

@login_required
@require_GET
def my_tasks(request):

    user_id = request.user.pk

    # Tasks created by me OR assigned to me
    tasks = Development.objects.filter(
        Q(user_id=user_id) | Q(assigned=user_id),
        is_deleted=0
    ).order_by('-created')

    results = {}
    counts = {}

    # Get category counts
    for category, db_type in ITEM_CATEGORIES.items():

        counts[category] = tasks.filter(type=db_type).count()

        category_tasks = tasks.filter(
            type=db_type
        )[:20]

        results[category] = list(category_tasks)

    # Collect creator and assignee IDs
    user_ids = set()

    for category_tasks in results.values():
        for task in category_tasks:
            user_ids.add(task.user_id)

            if task.assigned:
                user_ids.add(task.assigned)

    # Fetch users in one query
    user_map = {
        user.pk: user
        for user in Users.objects.filter(pk__in=user_ids)
    }

    response = {}

    for category, category_tasks in results.items():

        response[category] = []

        for task in category_tasks:

            creator = user_map.get(task.user_id)
            assigned_user = user_map.get(task.assigned)

            creator_name = (
                f'{creator.first_name} {creator.last_name}'.strip()
                if creator else 'Unknown'
            )

            assigned_name = (
                f'{assigned_user.first_name} {assigned_user.last_name}'.strip()
                if assigned_user else ''
            )

            STATUS_LABELS = {
                0: 'Open',
                1: 'In Progress',
                2: 'Completed',
                3: 'Verified',
            }

            status_label = STATUS_LABELS.get(
                task.status,
                f'Status {task.status}'
            )

            response[category].append({
                'id': task.pk,
                'title': task.title,
                'description': task.description or '',
                'status': task.status,
                'status_label': status_label,
                'created_by': creator_name,
                'assigned_to': assigned_name,
                'is_self_opened': task.user_id == user_id,
                'is_completed': task.status == 2, 
                'is_verified': task.status == 3,
                'created': timezone.localtime(
                    task.created
                ).strftime('%d %b %Y')
            })

    return JsonResponse({
        'status': True,
        'counts': counts,
        'results': response
    })

def get_elapsed_seconds(tracking, now=None):
    now = now or timezone.now()

    elapsed = tracking.accumulated_seconds or 0

    if tracking.status == 'RUNNING' and tracking.current_started_at:
        elapsed += int(
            (now - tracking.current_started_at).total_seconds()
        )

    return max(0, elapsed)


def can_access_task(user_id, dev_id):
    return Development.objects.filter(
        Q(user_id=user_id) | Q(assigned=user_id),
        id=dev_id,
        is_deleted=0
    ).exists()


@login_required
@require_GET
def current_tracking(request):
    user_id = request.user.pk

    tracking = DevelopmentTaskTracking.objects.filter(
        user_id=user_id,
        status='RUNNING'
    ).first()

    if not tracking:
        return JsonResponse({
            'status': True,
            'running': False,
            'result': None
        })

    task = Development.objects.filter(
        id=tracking.dev_id
    ).first()

    now = timezone.now()

    return JsonResponse({
        'status': True,
        'running': True,
        'result': {
            'tracking_id': tracking.id,
            'dev_id': tracking.dev_id,
            'title': task.title if task else 'Task',
            'status': tracking.status,
            'elapsed_seconds': get_elapsed_seconds(tracking, now)
        }
    })

TASK_IDLE_TIMEOUT_SECONDS = 30 * 60


def pause_stale_tracking(tracking, now):

    if tracking.status != 'RUNNING':
        return False

    last_activity = tracking.updated_at

    if not last_activity:
        return False

    idle_seconds = (now - last_activity).total_seconds()

    if idle_seconds < TASK_IDLE_TIMEOUT_SECONDS:
        return False

    # Stop crediting time at the inactivity threshold.
    pause_at = last_activity + timedelta(
        seconds=TASK_IDLE_TIMEOUT_SECONDS
    )

    tracking.accumulated_seconds = get_elapsed_seconds(
        tracking,
        pause_at
    )

    tracking.status = 'PAUSED'
    tracking.current_started_at = None
    tracking.ended_at = None
    tracking.updated_at = pause_at

    tracking.save(update_fields=[
        'accumulated_seconds',
        'status',
        'current_started_at',
        'ended_at',
        'updated_at'
    ])

    log_task_activity(
        dev_id=tracking.dev_id,
        user_id=tracking.user_id,
        action='TIMER_PAUSED',
        description='Timer automatically paused after 30 minutes of inactivity.'
    )

    return True




@login_required
@require_POST
def tracking_action(request):

    user_id = request.user.pk
    dev_id = request.POST.get('dev_id')
    action = request.POST.get('action', '').lower()

    # =====================================
    # VALIDATION
    # =====================================

    if not dev_id or not str(dev_id).isdigit():
        return JsonResponse({
            'status': False,
            'message': 'Invalid task.'
        }, status=400)

    dev_id = int(dev_id)

    if action not in ['start', 'resume', 'pause', 'stop', 'heartbeat']:
        return JsonResponse({
            'status': False,
            'message': 'Invalid tracking action.'
        }, status=400)

    if not can_access_task(user_id, dev_id):
        return JsonResponse({
            'status': False,
            'message': 'You do not have access to this task.'
        }, status=403)

    now = timezone.now()

    try:

        with transaction.atomic():

            # =====================================
            # LOCK AND GET TASK
            # =====================================

            task = Development.objects.select_for_update().filter(
                id=dev_id,
                is_deleted=0
            ).first()

            if not task:
                return JsonResponse({
                    'status': False,
                    'message': 'Task not found.'
                }, status=404)

            # =====================================
            # HEARTBEAT
            # =====================================

            if action == 'heartbeat':

                tracking = DevelopmentTaskTracking.objects.select_for_update().filter(
                    user_id=user_id,
                    dev_id=dev_id,
                    status='RUNNING'
                ).order_by('-id').first()

                if not tracking:
                    return JsonResponse({
                        'status': False,
                        'message': 'No running timer found.'
                    }, status=404)

                # Check for stale timer.
                if pause_stale_tracking(tracking, now):

                    return JsonResponse({
                        'status': True,
                        'message': 'Timer automatically paused due to inactivity.',
                        'tracking_id': tracking.id,
                        'dev_id': tracking.dev_id,
                        'tracking_status': 'PAUSED',
                        'elapsed_seconds': tracking.accumulated_seconds
                    })

                # Refresh heartbeat timestamp.
                tracking.updated_at = now
                tracking.save(update_fields=['updated_at'])

                return JsonResponse({
                    'status': True,
                    'message': 'Heartbeat received.',
                    'tracking_id': tracking.id,
                    'dev_id': tracking.dev_id,
                    'tracking_status': 'RUNNING',
                    'elapsed_seconds': get_elapsed_seconds(
                        tracking, now
                    )
                })

            # =====================================
            # START / RESUME TASK
            # =====================================

            if action in ['start', 'resume']:

                # Completed and Verified tasks cannot restart.
                if task.status in [3, 5]:

                    return JsonResponse({
                        'status': False,
                        'message': 'Completed or verified tasks cannot be started.'
                    }, status=400)

                # Find currently running task.
                running = DevelopmentTaskTracking.objects.select_for_update().filter(
                    user_id=user_id,
                    status='RUNNING'
                ).order_by('-id').first()

                # Check whether existing timer is stale.
                if running and pause_stale_tracking(running, now):
                    running = None

                # ---------------------------------
                # Same task is already running
                # ---------------------------------

                if running and running.dev_id == dev_id:

                    if task.status != 1:

                        old_status = task.status
                        task.status = 1
                        task.updated = now
                        task.save(update_fields=['status', 'updated'])

                        log_task_activity(
                            dev_id=dev_id,
                            user_id=user_id,
                            action='STATUS_CHANGED',
                            description=(
                                f'Task status changed from {old_status} '
                                'to 1 (In Progress) because timer is running.'
                            )
                        )

                    return JsonResponse({
                        'status': True,
                        'message': 'This task is already running.',
                        'tracking_id': running.id,
                        'dev_id': running.dev_id,
                        'tracking_status': running.status,
                        'elapsed_seconds': get_elapsed_seconds(
                            running, now
                        )
                    })

                # ---------------------------------
                # Stop previously running task
                # ---------------------------------

                if running:

                    previous_dev_id = running.dev_id

                    running.accumulated_seconds = get_elapsed_seconds(
                        running, now
                    )

                    running.status = 'STOPPED'
                    running.current_started_at = None
                    running.ended_at = now
                    running.updated_at = now
                    running.save()

                    log_task_activity(
                        dev_id=previous_dev_id,
                        user_id=user_id,
                        action='TIMER_STOPPED',
                        description=(
                            'Timer automatically stopped '
                            'because another task was started.'
                        )
                    )

                    previous_task = Development.objects.select_for_update().filter(
                        id=previous_dev_id,
                        is_deleted=0
                    ).first()

                    if previous_task and previous_task.status == 1:

                        previous_task.status = 0
                        previous_task.updated = now
                        previous_task.save(
                            update_fields=['status', 'updated']
                        )

                        log_task_activity(
                            dev_id=previous_dev_id,
                            user_id=user_id,
                            action='STATUS_CHANGED',
                            description=(
                                'Task status changed from 1 (In Progress) '
                                'to 0 (Open) because another task was started.'
                            )
                        )

                # ---------------------------------
                # Find latest paused session
                # ---------------------------------

                paused = DevelopmentTaskTracking.objects.select_for_update().filter(
                    user_id=user_id,
                    dev_id=dev_id,
                    status='PAUSED'
                ).order_by('-id').first()

                if paused:

                    paused.status = 'RUNNING'
                    paused.current_started_at = now
                    paused.ended_at = None
                    paused.updated_at = now
                    paused.save()

                    tracking = paused
                    message = 'Task timer resumed.'

                    log_task_activity(
                        dev_id=dev_id,
                        user_id=user_id,
                        action='TIMER_RESUMED',
                        description='Task timer resumed.'
                    )

                else:

                    tracking = DevelopmentTaskTracking.objects.create(
                        user_id=user_id,
                        dev_id=dev_id,
                        status='RUNNING',
                        accumulated_seconds=0,
                        current_started_at=now,
                        created_at=now,
                        updated_at=now
                    )

                    message = 'Task timer started.'

                    log_task_activity(
                        dev_id=dev_id,
                        user_id=user_id,
                        action='TIMER_STARTED',
                        description='Task timer started.'
                    )

                # ---------------------------------
                # Set task to In Progress
                # ---------------------------------

                if task.status != 1:

                    old_status = task.status
                    task.status = 1
                    task.updated = now
                    task.save(update_fields=['status', 'updated'])

                    log_task_activity(
                        dev_id=dev_id,
                        user_id=user_id,
                        action='STATUS_CHANGED',
                        description=(
                            f'Task status changed from {old_status} '
                            'to 1 (In Progress) because timer was started.'
                        )
                    )

            # =====================================
            # PAUSE / STOP TASK
            # =====================================

            else:

                tracking = DevelopmentTaskTracking.objects.select_for_update().filter(
                    user_id=user_id,
                    dev_id=dev_id,
                    status__in=['RUNNING', 'PAUSED']
                ).order_by('-id').first()

                if not tracking:

                    return JsonResponse({
                        'status': False,
                        'message': 'No active tracking session found.'
                    }, status=404)

                # Check inactivity before manual pause/stop.
                if tracking.status == 'RUNNING':

                    stale = pause_stale_tracking(tracking, now)

                    # If user requested pause, stale timer is already paused.
                    if stale and action == 'pause':

                        return JsonResponse({
                            'status': True,
                            'message': 'Timer automatically paused due to inactivity.',
                            'tracking_id': tracking.id,
                            'dev_id': tracking.dev_id,
                            'tracking_status': 'PAUSED',
                            'elapsed_seconds': tracking.accumulated_seconds
                        })

                    # Refresh tracking object after stale check.
                    tracking.refresh_from_db()

                    if tracking.status == 'RUNNING':

                        tracking.accumulated_seconds = get_elapsed_seconds(
                            tracking, now
                        )

                        tracking.current_started_at = None

                # ---------------------------------
                # Pause task
                # ---------------------------------

                if action == 'pause':

                    tracking.status = 'PAUSED'
                    tracking.ended_at = None
                    tracking.updated_at = now
                    tracking.save()

                    message = 'Task timer paused.'

                    log_task_activity(
                        dev_id=dev_id,
                        user_id=user_id,
                        action='TIMER_PAUSED',
                        description='Task timer paused.'
                    )

                    # Task remains In Progress.

                # ---------------------------------
                # Stop task
                # ---------------------------------

                else:

                    tracking.status = 'STOPPED'
                    tracking.ended_at = now
                    tracking.current_started_at = None
                    tracking.updated_at = now
                    tracking.save()

                    message = 'Task timer stopped.'

                    log_task_activity(
                        dev_id=dev_id,
                        user_id=user_id,
                        action='TIMER_STOPPED',
                        description='Task timer stopped.'
                    )

                    # Reset only In Progress tasks to Open.
                    if task.status == 1:

                        task.status = 0
                        task.updated = now
                        task.save(update_fields=['status', 'updated'])

                        log_task_activity(
                            dev_id=dev_id,
                            user_id=user_id,
                            action='STATUS_CHANGED',
                            description=(
                                'Task status changed from 1 (In Progress) '
                                'to 0 (Open) because timer was stopped.'
                            )
                        )

            # =====================================
            # FINAL RESPONSE
            # =====================================

            return JsonResponse({
                'status': True,
                'message': message,
                'tracking_id': tracking.id,
                'dev_id': tracking.dev_id,
                'tracking_status': tracking.status,
                'elapsed_seconds': get_elapsed_seconds(
                    tracking, now
                )
            })

    except Exception as e:

        return JsonResponse({
            'status': False,
            'message': 'Unable to update task timer.',
            'error': str(e)
        }, status=500)


MAX_ATTENDANCE_SECONDS = 8 * 60 * 60


def close_expired_attendance(user_ids, now=None):

    now = now or timezone.now()

    expired_records = Attendance.objects.filter(
        user_id__in=user_ids,
        clock_out__isnull=True,
        clock_in__lte=now - timedelta(seconds=MAX_ATTENDANCE_SECONDS)
    )

    closed_count = 0

    with transaction.atomic():

        records = expired_records.select_for_update()

        for attendance in records:

            cutoff_time = attendance.clock_in + timedelta(
                seconds=MAX_ATTENDANCE_SECONDS
            )

            attendance.clock_out = cutoff_time
            attendance.status = 'completed'
            attendance.updated_at = now

            attendance.save(update_fields=[
                'clock_out',
                'status',
                'updated_at'
            ])

            closed_count += 1

    return closed_count


def get_tracking_elapsed_seconds(tracking, now=None):
    total = tracking.accumulated_seconds or 0

    if tracking.status == 'RUNNING' and tracking.current_started_at:
        now = now or timezone.now()

        elapsed = (now - tracking.current_started_at).total_seconds()
        total += max(0, int(elapsed))

    return total


@login_required
@require_GET
def task_workspace_detail(request, dev_id):

    user_id = request.user.pk

    # 1. Check task access
    task = Development.objects.filter(
        id=dev_id,
        is_deleted=0
    ).filter(
        Q(user_id=user_id) | Q(assigned=user_id)
    ).first()

    if not task:
        return JsonResponse({
            'status': False,
            'message': 'Task not found or access denied.'
        }, status=404)

    # 2. Collect user IDs needed for display
    comments = list(
        DevelopmentComment.objects.filter(
            dev_id=dev_id
        ).order_by('-created_at')[:100]
    )

    activities = list(
        DevelopmentActivityLog.objects.filter(
            dev_id=dev_id
        ).order_by('-created_at')[:100]
    )
        
    tracking_records = list(
        DevelopmentTaskTracking.objects.filter(
            dev_id=dev_id
        ).order_by('-created_at')[:100]
    )


    user_ids = {
        task.user_id,
        task.assigned
    }

    user_ids.update(c.user_id for c in comments)
    user_ids.update(a.user_id for a in activities)
    user_ids.update(t.user_id for t in tracking_records)

    user_ids.discard(None)

    users = Users.objects.filter(
        id__in=user_ids
    ).only(
        'id', 'first_name', 'last_name', 'email'
    )

    user_map = {
        u.id: {
            'id': u.id,
            'name': (
                f'{u.first_name or ""} {u.last_name or ""}'
            ).strip(),
            'email': u.email or ''
        }
        for u in users
    }

    

    # 3. Collect task screenshots
    image_records = DevelopmentImages.objects.filter(
        dev_id=dev_id
    ).order_by('id')

    attachments = []

    for image in image_records:
        attachments.append({
            'id': image.id,
            'type': 'image',
            'name': image.image.split('/')[-1],
            'url': default_storage.url(image.image)
        })

    # Support the original single-image field as a fallback
    if not attachments and task.image:
        attachments.append({
            'id': None,
            'type': 'image',
            'name': task.image.split('/')[-1],
            'url': default_storage.url(task.image)
        })

    # 4. Video attachment
    video = None

    if task.video:
        video = {
            'name': task.video.split('/')[-1],
            'url': default_storage.url(task.video)
        }

    # 5. Comments
    comment_data = []

    for comment in comments:
        author = user_map.get(comment.user_id, {})

        comment_data.append({
            'id': comment.id,
            'comment': comment.comment,
            'user_id': comment.user_id,
            'user_name': author.get('name', 'Unknown user'),
            'created_at': (
                comment.created_at.isoformat()
                if comment.created_at else None
            )
        })

    # 6. Activity history
    history_data = []

    for activity in activities:
        author = user_map.get(activity.user_id, {})

        history_data.append({
            'id': activity.id,
            'action': activity.action,
            'description': activity.description or '',
            'user_id': activity.user_id,
            'user_name': author.get('name', 'Unknown user'),
            'created_at': (
                activity.created_at.isoformat()
                if activity.created_at else None
            )
        })

    # 7. Time tracking history
    tracking_data = []

    for tracking in tracking_records:

        tracking_data.append({
            'id': tracking.id,

            'user_id': tracking.user_id,

            'user_name': user_map.get(
                tracking.user_id, {}
            ).get('name', 'Unknown user'),

            'status': tracking.status,

            'elapsed_seconds': get_tracking_elapsed_seconds(
                tracking
            ),

            'accumulated_seconds': tracking.accumulated_seconds,

            'started_at': (
                tracking.current_started_at.isoformat()
                if tracking.current_started_at else None
            ),

            'ended_at': (
                tracking.ended_at.isoformat()
                if tracking.ended_at else None
            ),

            'created_at': (
                tracking.created_at.isoformat()
                if tracking.created_at else None
            )
        })

    # 8. Final response
    return JsonResponse({
        'status': True,
        'task': {
            'id': task.id,
            'title': task.title,
            'description': task.description or '',
            'type': task.type,
            'status': task.status,
            'is_published': task.is_published,
            'created_at': (
                task.created.isoformat()
                if task.created else None
            ),
            'updated_at': (
                task.updated.isoformat()
                if task.updated else None
            ),
            'creator': user_map.get(task.user_id),
            'assigned': user_map.get(task.assigned),
            'attachments': attachments,
            'video': video
        },
        'comments': comment_data,
        'history': history_data,
        'tracking': tracking_data
    })


@login_required
@require_POST
def add_task_comment(request, dev_id):

    user_id = request.user.pk

    # Check whether user can access this task
    task = Development.objects.filter(
        id=dev_id,
        is_deleted=0
    ).filter(
        Q(user_id=user_id) | Q(assigned=user_id)
    ).first()

    if not task:
        return JsonResponse({
            'status': False,
            'message': 'Task not found or access denied.'
        }, status=404)

    # Get comment
    comment_text = request.POST.get('comment', '').strip()

    if not comment_text:
        return JsonResponse({
            'status': False,
            'message': 'Please enter a comment.'
        }, status=400)

    if len(comment_text) > 10000:
        return JsonResponse({
            'status': False,
            'message': 'Comment cannot exceed 10,000 characters.'
        }, status=400)

    now = timezone.now()

    # Save comment
    comment = DevelopmentComment.objects.create(
        dev_id=dev_id,
        user_id=user_id,
        comment=comment_text,
        created_at=now,
        updated_at=None
    )

    # Automatically add activity history
    DevelopmentActivityLog.objects.create(
        dev_id=dev_id,
        user_id=user_id,
        action='COMMENT_ADDED',
        description='Added a comment',
        created_at=now
    )

    user = Users.objects.filter(id=user_id).first()

    user_name = ''

    if user:
        user_name = (
            f'{user.first_name or ""} {user.last_name or ""}'
        ).strip()

    return JsonResponse({
        'status': True,
        'message': 'Comment added successfully.',
        'comment': {
            'id': comment.id,
            'comment': comment.comment,
            'user_id': user_id,
            'user_name': user_name or 'Unknown user',
            'created_at': now.isoformat()
        }
    })


def log_task_activity(dev_id, user_id, action, description=''):
    """
    Save an activity entry for a task.
    """

    return DevelopmentActivityLog.objects.create(
        dev_id=dev_id,
        user_id=user_id,
        action=action,
        description=description,
        created_at=timezone.now()
    )



@login_required
@require_POST
def update_task_status(request, dev_id):

    user_id = request.user.pk

    # Validate requested status
    try:
        new_status = int(request.POST.get('status', -1))
    except (TypeError, ValueError):
        return JsonResponse({
            'status': False,
            'message': 'Invalid task status.'
        }, status=400)

    if new_status not in [0, 1, 2, 3]:
        return JsonResponse({
            'status': False,
            'message': 'Invalid task status.'
        }, status=400)

    # Only user ID 1 can verify tasks
    if new_status == 3 and user_id != 1:
        return JsonResponse({
            'status': False,
            'message': 'You are not authorized to verify this task.'
        }, status=403)

    try:
        with transaction.atomic():

            # Lock the task while updating its status
            task = Development.objects.select_for_update().filter(
                id=dev_id,
                is_deleted=0
            ).filter(
                Q(user_id=user_id) | Q(assigned=user_id)
            ).first()

            if not task:
                return JsonResponse({
                    'status': False,
                    'message': 'Task not found or access denied.'
                }, status=404)

            old_status = task.status

            # No change required
            if old_status == new_status:
                return JsonResponse({
                    'status': True,
                    'message': 'Task status is already up to date.',
                    'status_value': task.status
                })

            # Update task status
            task.status = new_status
            task.updated = timezone.now()

            task.save(update_fields=['status', 'updated'])

            # If completed or verified, stop all running sessions
            if new_status in [2, 3, 5]:

                now = timezone.now()

                running_sessions = DevelopmentTaskTracking.objects.select_for_update().filter(
                    dev_id=dev_id,
                    status='RUNNING'
                )

                for tracking in running_sessions:

                    elapsed = get_elapsed_seconds(tracking, now)

                    tracking.accumulated_seconds += elapsed
                    tracking.status = 'STOPPED'
                    tracking.current_started_at = None
                    tracking.ended_at = now
                    tracking.updated_at = now

                    tracking.save()

                    log_task_activity(
                        dev_id=dev_id,
                        user_id=tracking.user_id,
                        action='TIMER_STOPPED',
                        description=(
                            'Timer automatically stopped because '
                            'the task was completed or verified.'
                        )
                    )

            # Record status activity
            log_task_activity(
                dev_id=task.id,
                user_id=user_id,
                action='STATUS_CHANGED',
                description=(
                    f'Task status changed from '
                    f'{old_status} to {new_status}.'
                )
            )

        return JsonResponse({
            'status': True,
            'message': 'Task status updated successfully.',
            'old_status': old_status,
            'new_status': new_status
        })

    except Exception as e:

        return JsonResponse({
            'status': False,
            'message': 'Unable to update task status.',
            'error': str(e)
        }, status=500)

def merge_time_intervals(intervals):
    """
    Merge overlapping or touching datetime intervals.
    Each interval is (start, end).
    """
    intervals = sorted(
        [(start, end) for start, end in intervals if start < end],
        key=lambda item: item[0]
    )

    merged = []

    for start, end in intervals:
        if not merged or start > merged[-1][1]:
            merged.append([start, end])
        else:
            merged[-1][1] = max(merged[-1][1], end)

    return [(start, end) for start, end in merged]


def intersect_intervals(first, second):
    """
    Return the overlap between two collections of intervals.
    """
    result = []

    for start1, end1 in first:
        for start2, end2 in second:

            start = max(start1, start2)
            end = min(end1, end2)

            if start < end:
                result.append((start, end))

    return merge_time_intervals(result)


def interval_seconds(intervals):
    return sum(
        max(0, int((end - start).total_seconds()))
        for start, end in intervals
    )


def format_duration(seconds):
    seconds = max(0, int(seconds))

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    return f"{hours}h {minutes}m"


@login_required(login_url='/accounts/login/')
def today_activity(request):

    user_id = request.user.pk
    now = timezone.now()
    today = timezone.localdate()

    MAX_WORK_SECONDS = 8 * 60 * 60

    # Today's Activity reporting starts at 9:00 AM IST
    day_start = timezone.make_aware(
        datetime.combine(
            today,
            datetime.min.time()
        ).replace(hour=9),
        timezone.get_current_timezone()
    )

    # Next calendar day midnight
    next_day = day_start + timedelta(days=1)
    next_day = next_day.replace(hour=0)

    # Do not calculate beyond current time
    calculation_end = min(now, next_day)

    # -------------------------------------------------
    # HELPER 1: LIMIT WORKING INTERVALS TO 8 HOURS
    # -------------------------------------------------

    def cap_working_intervals(intervals, max_seconds):

        capped_intervals = []
        remaining_seconds = max_seconds

        for start, end in intervals:

            if remaining_seconds <= 0:
                break

            duration = (end - start).total_seconds()

            if duration <= 0:
                continue

            if duration <= remaining_seconds:

                capped_intervals.append((start, end))
                remaining_seconds -= duration

            else:

                capped_end = start + timedelta(
                    seconds=remaining_seconds
                )

                capped_intervals.append(
                    (start, capped_end)
                )

                remaining_seconds = 0

        return capped_intervals

    # -------------------------------------------------
    # HELPER 2: SUBTRACT BREAKS FROM ATTENDANCE
    # -------------------------------------------------

    def subtract_intervals(base_intervals, excluded_intervals):

        result = []

        excluded_intervals = merge_time_intervals(
            excluded_intervals
        )

        for base_start, base_end in base_intervals:

            remaining = [(base_start, base_end)]

            for exclude_start, exclude_end in excluded_intervals:

                updated_remaining = []

                for start, end in remaining:

                    # No overlap
                    if exclude_end <= start or exclude_start >= end:
                        updated_remaining.append((start, end))
                        continue

                    # Portion before break
                    if start < exclude_start:
                        updated_remaining.append(
                            (start, exclude_start)
                        )

                    # Portion after break
                    if exclude_end < end:
                        updated_remaining.append(
                            (exclude_end, end)
                        )

                remaining = updated_remaining

                if not remaining:
                    break

            result.extend(remaining)

        return merge_time_intervals(result)

    # -------------------------------------------------
    # 1. GET TODAY'S ATTENDANCE INTERVALS
    # -------------------------------------------------

    attendance_records = Attendance.objects.filter(
        user_id=user_id,
        clock_in__lt=calculation_end
    ).filter(
        Q(clock_out__isnull=True) |
        Q(clock_out__gt=day_start)
    ).order_by('clock_in')


    attendance_intervals = []

    attendance_intervals = []

    for attendance in attendance_records:

        print("\n========== ATTENDANCE DEBUG ==========")
        print("ID:", attendance.id)
        print("CLOCK IN RAW:", attendance.clock_in)
        print("CLOCK OUT RAW:", attendance.clock_out)
        print("CLOCK IN LOCAL:", timezone.localtime(attendance.clock_in))

        if attendance.clock_out:
            print("CLOCK OUT LOCAL:", timezone.localtime(attendance.clock_out))

        attendance_start = max(
            attendance.clock_in,
            day_start
        )

        attendance_end = attendance.clock_out or now

        attendance_end = min(
            attendance_end,
            calculation_end
        )

        print("CALCULATED START:", attendance_start)
        print("CALCULATED END:", attendance_end)
        print("VALID INTERVAL:", attendance_start < attendance_end)

        if attendance_start < attendance_end:
            attendance_intervals.append(
                (attendance_start, attendance_end)
            )

    attendance_intervals = merge_time_intervals(
        attendance_intervals
    )

    print("\nFINAL ATTENDANCE INTERVALS:")
    print(attendance_intervals)

    # -------------------------------------------------
    # 2. GET TODAY'S RECORDED BREAK INTERVALS
    # -------------------------------------------------

    break_records = AttendanceBreak.objects.filter(
        user_id=user_id,
        break_start__lt=calculation_end
    ).filter(
        Q(break_end__isnull=True) |
        Q(break_end__gt=day_start)
    ).order_by('break_start')

    break_intervals = []

    for break_record in break_records:

        break_start = max(
            break_record.break_start,
            day_start
        )

        # An ongoing break is calculated up to current time
        break_end = break_record.break_end or now

        break_end = min(
            break_end,
            calculation_end
        )

        if break_start < break_end:

            break_intervals.append(
                (break_start, break_end)
            )

    break_intervals = merge_time_intervals(
        break_intervals
    )

    # -------------------------------------------------
    # 3. CALCULATE NET WORKING INTERVALS
    # -------------------------------------------------

    # Remove lunch and other breaks from attendance
    working_intervals = subtract_intervals(
        attendance_intervals,
        break_intervals
    )

    # Apply maximum 8 working hours chronologically
    working_intervals = cap_working_intervals(
        working_intervals,
        MAX_WORK_SECONDS
    )

    clocked_seconds = interval_seconds(
        working_intervals
    )

    # -------------------------------------------------
    # 4. RECONSTRUCT TASK TIMER INTERVALS
    # -------------------------------------------------

    timer_actions = [
        'TIMER_STARTED',
        'TIMER_RESUMED',
        'TIMER_PAUSED',
        'TIMER_STOPPED'
    ]

    # Latest timer event before today
    previous_event = DevelopmentActivityLog.objects.filter(
        user_id=user_id,
        action__in=timer_actions,
        created_at__lt=day_start
    ).order_by('-created_at', '-id').first()

    # Today's timer events
    events = list(
        DevelopmentActivityLog.objects.filter(
            user_id=user_id,
            action__in=timer_actions,
            created_at__gte=day_start,
            created_at__lt=calculation_end
        ).order_by('created_at', 'id')
    )

    active_intervals = []

    running_task_id = None
    running_since = None

    # Restore timer state at midnight
    if previous_event and previous_event.action in (
        'TIMER_STARTED',
        'TIMER_RESUMED'
    ):

        running_task_id = previous_event.dev_id
        running_since = day_start

    # Process today's timer events
    for event in events:

        event_time = max(
            event.created_at,
            day_start
        )

        if event.action in (
            'TIMER_STARTED',
            'TIMER_RESUMED'
        ):

            # Close previous running interval
            if running_task_id is not None and running_since:

                if running_since < event_time:

                    active_intervals.append(
                        (running_since, event_time)
                    )

            running_task_id = event.dev_id
            running_since = event_time

        elif event.action in (
            'TIMER_PAUSED',
            'TIMER_STOPPED'
        ):

            if (
                running_task_id == event.dev_id
                and running_since
            ):

                if running_since < event_time:

                    active_intervals.append(
                        (running_since, event_time)
                    )

                running_task_id = None
                running_since = None

    # Close currently running interval
    if running_task_id is not None and running_since:

        if running_since < calculation_end:

            active_intervals.append(
                (running_since, calculation_end)
            )

    active_intervals = merge_time_intervals(
        active_intervals
    )

    # -------------------------------------------------
    # 5. COUNT TASK TIME ONLY DURING NET WORKING HOURS
    # -------------------------------------------------

    active_intervals = intersect_intervals(
        active_intervals,
        working_intervals
    )

    active_seconds = interval_seconds(
        active_intervals
    )

    # Safety: active time cannot exceed working time
    active_seconds = min(
        active_seconds,
        clocked_seconds
    )

    # Untracked time
    untracked_seconds = max(
        0,
        clocked_seconds - active_seconds
    )

    # Task utilization
    productivity = (
        round(
            (active_seconds / clocked_seconds) * 100,
            1
        )
        if clocked_seconds > 0
        else 0
    )

    # -------------------------------------------------
    # 6. CURRENTLY RUNNING TASK
    # -------------------------------------------------

    current_task = None

    running_tracking = DevelopmentTaskTracking.objects.filter(
        user_id=user_id,
        status='RUNNING'
    ).first()

    if running_tracking:

        task = Development.objects.filter(
            id=running_tracking.dev_id,
            is_deleted=0
        ).first()

        if task:

            current_task = {
                'id': task.id,
                'title': task.title
            }

    # -------------------------------------------------
    # 7. HOURLY ACTIVITY CHART
    # -------------------------------------------------

    chart = []

    for hour in range(9, 24):

        hour_start = day_start.replace(
            hour=hour,
            minute=0,
            second=0,
            microsecond=0
        )

        hour_end = hour_start + timedelta(hours=1)

        # Active time
        active_in_hour = intersect_intervals(
            active_intervals,
            [(hour_start, hour_end)]
        )

        # Net working time (attendance minus breaks)
        clocked_in_hour = intersect_intervals(
            working_intervals,
            [(hour_start, hour_end)]
        )

        hour_active_seconds = interval_seconds(
            active_in_hour
        )

        hour_clocked_seconds = interval_seconds(
            clocked_in_hour
        )

        hour_untracked_seconds = max(
            0,
            hour_clocked_seconds - hour_active_seconds
        )

        label = (
            f"{hour - 12 if hour > 12 else hour}"
            f"{'PM' if hour >= 12 else 'AM'}"
        )

        chart.append({

            'hour': hour,
            'label': label,

            'active_seconds': hour_active_seconds,

            'untracked_seconds': hour_untracked_seconds,

            'clocked_seconds': hour_clocked_seconds
        })

    # -------------------------------------------------
    # 8. RESPONSE
    # -------------------------------------------------

    return JsonResponse({

        'success': True,
        'date': today.isoformat(),

        'clocked_seconds': clocked_seconds,
        'active_seconds': active_seconds,
        'untracked_seconds': untracked_seconds,

        'clocked_time': format_duration(clocked_seconds),
        'active_time': format_duration(active_seconds),
        'untracked_time': format_duration(untracked_seconds),

        'productivity': productivity,

        'current_task': current_task,

        'chart': chart
    })




@login_required
@require_GET
def task_manager_list(request):

    user_id = request.user.pk

    # -------------------------------------------------
    # 1. Base queryset: tasks created by me OR assigned to me
    # -------------------------------------------------
    base_queryset = Development.objects.filter(
        Q(user_id=user_id) | Q(assigned=user_id)
    )

    # Active and deleted tasks
    active_queryset = base_queryset.filter(is_deleted=0)
    deleted_queryset = base_queryset.filter(is_deleted=1)

    # -------------------------------------------------
    # 2. Read filters
    # -------------------------------------------------
    category = request.GET.get('category', 'all').lower()
    status = request.GET.get('status', 'all').lower()
    search = request.GET.get('search', '').strip()

    category_mapping = {
        'ticket': 'BUG_FIXING',
        'instant': 'INSTANT',
        'development': 'DEVELOPMENT',
        'future': 'FUTURE',
    }

    # -------------------------------------------------
    # 3. Category counts (all categories)
    # -------------------------------------------------
    category_counts = {
        'ticket': active_queryset.filter(
            type='BUG_FIXING'
        ).count(),

        'instant': active_queryset.filter(
            type='INSTANT'
        ).count(),

        'development': active_queryset.filter(
            type='DEVELOPMENT'
        ).count(),

        'future': active_queryset.filter(
            type='FUTURE'
        ).count(),
    }

    # -------------------------------------------------
    # 4. Apply selected category
    # -------------------------------------------------
    queryset = base_queryset

    if category in category_mapping:
        queryset = queryset.filter(
            type=category_mapping[category]
        )

    elif category != 'all':
        return JsonResponse({
            'status': False,
            'message': 'Invalid category.'
        }, status=400)

    # -------------------------------------------------
    # 5. Status counts (selected category only)
    #    Calculate before applying selected status/search
    # -------------------------------------------------
    category_active_queryset = queryset.filter(is_deleted=0)
    category_deleted_queryset = queryset.filter(is_deleted=1)

    status_counts = {
        'all': category_active_queryset.count(),

        'open': category_active_queryset.filter(
            status=0
        ).count(),

        'in_progress': category_active_queryset.filter(
            status=1
        ).count(),

        'review': category_active_queryset.filter(
            status=2
        ).count(),

        'verified': category_active_queryset.filter(
            status=5
        ).count(),

        'completed': category_active_queryset.filter(
            status=3
        ).count(),

        'deleted': category_deleted_queryset.count(),
    }

    # -------------------------------------------------
    # 6. Apply selected status filter
    # -------------------------------------------------
    if status == 'deleted':
        queryset = queryset.filter(is_deleted=1)

    elif status == 'all':
        queryset = queryset.filter(is_deleted=0)

    else:
        status_mapping = {
            'open': 0,
            'in_progress': 1,
            'review': 2,
            'completed': 3,
            'verified': 5,
        }

        if status not in status_mapping:
            return JsonResponse({
                'status': False,
                'message': 'Invalid status filter.'
            }, status=400)

        queryset = queryset.filter(
            is_deleted=0,
            status=status_mapping[status]
        )

    # -------------------------------------------------
    # 7. Search
    # -------------------------------------------------
    if search:
        queryset = queryset.filter(
            Q(title__icontains=search) |
            Q(description__icontains=search)
        )

    # -------------------------------------------------
    # 8. Pagination
    # -------------------------------------------------
    try:
        page = max(int(request.GET.get('page', 1)), 1)
        page_size = int(request.GET.get('page_size', 25))
        page_size = min(max(page_size, 1), 100)

    except (ValueError, TypeError):
        return JsonResponse({
            'status': False,
            'message': 'Invalid pagination values.'
        }, status=400)

    total_records = queryset.count()

    total_pages = (
        (total_records + page_size - 1) // page_size
    )

    tasks = list(
        queryset.order_by('-created', '-id')[
            (page - 1) * page_size:
            page * page_size
        ]
    )

    # -------------------------------------------------
    # 9. Fetch creator and assigned user names
    #    in one query (avoid N+1 queries)
    # -------------------------------------------------
    user_ids = set()

    for task in tasks:
        user_ids.add(task.user_id)

        if task.assigned:
            user_ids.add(task.assigned)

    users = Users.objects.filter(
        id__in=user_ids
    ).values(
        'id',
        'first_name',
        'last_name'
    )

    user_names = {
        user['id']: (
            f"{user['first_name'] or ''} "
            f"{user['last_name'] or ''}"
        ).strip()
        for user in users
    }

    # -------------------------------------------------
    # 10. Prepare task records
    # -------------------------------------------------
    task_data = []

    for task in tasks:

        task_data.append({
            'id': task.id,
            'title': task.title,
            'description': task.description or '',
            'type': task.type,
            'status': task.status,

            'status_label': {
                0: 'Open',
                1: 'In Progress',
                2: 'In Review',
                3: 'Completed',
                5: 'Verified',
            }.get(task.status, 'Unknown'),

            'created_by': task.user_id,

            'created_by_name': user_names.get(
                task.user_id, 'Unknown'
            ),

            'assigned': task.assigned,

            'assigned_name': user_names.get(
                task.assigned, 'Unassigned'
            ) if task.assigned else 'Unassigned',

            'created': task.created.strftime(
                '%Y-%m-%d %H:%M:%S'
            ) if task.created else None,

            'is_deleted': task.is_deleted,
        })

    # -------------------------------------------------
    # 11. Response
    # -------------------------------------------------
    return JsonResponse({
        'status': True,

        'scope': 'mine',

        'category_counts': category_counts,

        'status_counts': status_counts,

        'tasks': task_data,

        'pagination': {
            'current_page': page,
            'page_size': page_size,
            'total_records': total_records,
            'total_pages': total_pages,
            'has_next': page < total_pages,
            'has_previous': page > 1,
        }
    })


@login_required
@require_POST
def delete_task(request, task_id):

    user_id = request.user.pk

    # Only allow deletion of tasks created by or assigned to the user
    task = Development.objects.filter(
        Q(user_id=user_id) | Q(assigned=user_id),
        id=task_id,
        is_deleted=0
    ).first()

    if not task:
        return JsonResponse({
            'status': False,
            'message': 'Task not found or already deleted.'
        }, status=404)

    # Soft delete
    task.is_deleted = 1
    task.updated = timezone.now()

    task.save(update_fields=['is_deleted', 'updated'])

    return JsonResponse({
        'status': True,
        'message': 'Task deleted successfully.',
        'task_id': task.id
    })

def merge_time_intervals(intervals):
    """Merge overlapping time intervals."""

    if not intervals:
        return []

    intervals = sorted(intervals, key=lambda x: x[0])
    merged = [list(intervals[0])]

    for start, end in intervals[1:]:
        last = merged[-1]

        if start <= last[1]:
            last[1] = max(last[1], end)
        else:
            merged.append([start, end])

    return [(start, end) for start, end in merged]


def interval_seconds(intervals):
    return sum(
        max(0, int((end - start).total_seconds()))
        for start, end in intervals
    )


def intersect_intervals(first, second):
    """Return the intersections between two sets of intervals."""

    result = []

    for start1, end1 in first:
        for start2, end2 in second:

            start = max(start1, start2)
            end = min(end1, end2)

            if start < end:
                result.append((start, end))

    return merge_time_intervals(result)


def subtract_intervals(base_intervals, excluded_intervals):
    """Subtract breaks from attendance intervals."""

    result = []

    excluded = merge_time_intervals(excluded_intervals)

    for start, end in base_intervals:

        cursor = start

        for break_start, break_end in excluded:

            if break_end <= cursor:
                continue

            if break_start >= end:
                break

            if break_start > cursor:
                result.append((cursor, min(break_start, end)))

            cursor = max(cursor, break_end)

            if cursor >= end:
                break

        if cursor < end:
            result.append((cursor, end))

    return result


def format_duration(seconds):

    seconds = max(0, int(seconds))

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60

    return f"{hours}h {minutes:02d}m"


def format_clock(value):

    if not value:
        return "—"

    return timezone.localtime(value).strftime("%I:%M %p")


def get_task_active_intervals(user_ids, start_dt, end_dt):

    logs = DevelopmentActivityLog.objects.filter(
        user_id__in=user_ids,
        created_at__lt=end_dt,
        action__in=[
            'TIMER_STARTED',
            'TIMER_RESUMED',
            'TIMER_PAUSED',
            'TIMER_STOPPED',
        ]
    ).order_by(
        'user_id',
        'dev_id',
        'created_at',
        'id'
    )

    running = {}
    intervals = {}

    for log in logs:

        key = (log.user_id, log.dev_id)
        event_time = log.created_at

        if log.action in ('TIMER_STARTED', 'TIMER_RESUMED'):

            if key not in running:
                running[key] = event_time

        elif log.action in ('TIMER_PAUSED', 'TIMER_STOPPED'):

            if key in running:

                interval_start = running.pop(key)

                interval_start = max(
                    interval_start,
                    start_dt
                )

                interval_end = min(
                    event_time,
                    end_dt
                )

                if interval_start < interval_end:

                    intervals.setdefault(
                        log.user_id, []
                    ).append((
                        interval_start,
                        interval_end
                    ))

    # Include timers that are still running.
    for key, timer_start in running.items():

        user_id, dev_id = key

        tracking = DevelopmentTaskTracking.objects.filter(
            user_id=user_id,
            dev_id=dev_id,
            status='RUNNING'
        ).exists()

        if not tracking:
            continue

        interval_start = max(
            timer_start,
            start_dt
        )

        interval_end = min(
            timezone.now(),
            end_dt
        )

        if interval_start < interval_end:

            intervals.setdefault(
                user_id, []
            ).append((
                interval_start,
                interval_end
            ))

    return {
        user_id: merge_time_intervals(user_intervals)
        for user_id, user_intervals in intervals.items()
    }


def cap_daily_intervals(intervals, max_seconds=8 * 3600):
    """
    Credit actual attendance intervals chronologically,
    up to a maximum of 8 hours.
    """

    result = []
    remaining = max_seconds

    for start, end in merge_time_intervals(intervals):

        if remaining <= 0:
            break

        duration = int((end - start).total_seconds())

        if duration <= 0:
            continue

        credited = min(duration, remaining)

        result.append((
            start,
            start + timedelta(seconds=credited)
        ))

        remaining -= credited

    return result



def get_effective_attendance_end(attendance, now=None):

    now = now or timezone.now()

    maximum_end = attendance.clock_in + timedelta(
        seconds=MAX_ATTENDANCE_SECONDS
    )

    actual_end = attendance.clock_out or now

    return min(actual_end, maximum_end)


@login_required
@require_GET
def development_report_api(request):

    today = timezone.localdate()
    now = timezone.now()

    REPORT_START_HOUR = 9
    DAILY_MAX_SECONDS = 8 * 3600

    # --------------------------------------------------
    # 1. DATE FILTERS
    # --------------------------------------------------

    try:
        start_date = datetime.strptime(
            request.GET.get(
                'start_date',
                (today - timedelta(days=6)).isoformat()
            ),
            '%Y-%m-%d'
        ).date()

        end_date = datetime.strptime(
            request.GET.get(
                'end_date',
                today.isoformat()
            ),
            '%Y-%m-%d'
        ).date()

    except ValueError:
        return JsonResponse({
            'status': False,
            'message': 'Invalid date format.'
        }, status=400)

    if end_date < start_date:
        return JsonResponse({
            'status': False,
            'message': 'End date cannot be before start date.'
        }, status=400)

    if (end_date - start_date).days > 30:
        return JsonResponse({
            'status': False,
            'message': 'Maximum report range is 31 days.'
        }, status=400)

    # Reporting day: 9 AM to next day 9 AM.
    start_dt = timezone.make_aware(
        datetime.combine(
            start_date,
            time(REPORT_START_HOUR, 0)
        )
    )

    end_dt = timezone.make_aware(
        datetime.combine(
            end_date + timedelta(days=1),
            time(REPORT_START_HOUR, 0)
        )
    )

    # --------------------------------------------------
    # 2. TEAM PERMISSIONS
    # --------------------------------------------------

    team_role = MasterAdminTeamRole.objects.filter(
        user_id=request.user.pk,
        is_active=True
    ).first()

    if not team_role:
        return JsonResponse({
            'status': False,
            'message': 'Access denied.'
        }, status=403)

    if team_role.role == 'SUPER_ADMIN':

        if not has_permission(
            request.user.pk,
            'development_report_team'
        ):
            return JsonResponse({
                'status': False,
                'message': 'Permission denied.'
            }, status=403)

    elif team_role.role == 'ADMIN':

        if not has_permission(
            request.user.pk,
            'development_report_team'
        ):
            return JsonResponse({
                'status': False,
                'message': 'Permission denied.'
            }, status=403)

    elif team_role.role == 'DEVELOPER':

        if not has_permission(
            request.user.pk,
            'development_report_own'
        ):
            return JsonResponse({
                'status': False,
                'message': 'Permission denied.'
            }, status=403)

    else:
        return JsonResponse({
            'status': False,
            'message': 'Access denied.'
        }, status=403)

    # --------------------------------------------------
    # 3. TEAM MEMBER FILTER
    # --------------------------------------------------

    selected_user = request.GET.get(
        'user_id', ''
    ).strip()

    search = request.GET.get(
        'search', ''
    ).strip()

    if team_role.role == 'DEVELOPER':

        user_ids = [request.user.pk]

    else:

        user_ids = list(
            MasterAdminTeamRole.objects.filter(
                is_active=True
            ).values_list(
                'user_id',
                flat=True
            )
        )

    if selected_user:

        try:
            selected_user_id = int(selected_user)

        except ValueError:
            return JsonResponse({
                'status': False,
                'message': 'Invalid team member.'
            }, status=400)

        if selected_user_id not in user_ids:
            return JsonResponse({
                'status': False,
                'message': 'You cannot view this team member.'
            }, status=403)

        user_ids = [selected_user_id]

    # --------------------------------------------------
    # 4. TEAM MEMBER NAMES
    # --------------------------------------------------

    user_records = Users.objects.filter(
        id__in=user_ids
    ).values(
        'id',
        'first_name',
        'last_name'
    )

    role_records = MasterAdminTeamRole.objects.filter(
        user_id__in=user_ids
    ).values(
        'user_id',
        'display_name'
    )

    user_names = {}

    for user in user_records:

        user_names[user['id']] = (
            f"{user['first_name']} {user['last_name']}"
        ).strip()

    for role in role_records:

        if role['display_name']:
            user_names[role['user_id']] = (
                role['display_name']
            )

    now = timezone.now()

    close_expired_attendance(
        user_ids=user_ids,
        now=now
    )        

    # --------------------------------------------------
    # 5. ATTENDANCE RECORDS
    # Include sessions overlapping the report period.
    # --------------------------------------------------

    attendance_records = Attendance.objects.filter(
        user_id__in=user_ids,
        clock_in__lt=end_dt
    ).filter(
        Q(clock_out__isnull=True) |
        Q(clock_out__gt=start_dt)
    ).order_by('clock_in')

    # --------------------------------------------------
    # 6. TASK TIMER INTERVALS
    # --------------------------------------------------

    task_intervals = get_task_active_intervals(
        user_ids,
        start_dt,
        end_dt
    )

    # --------------------------------------------------
    # 7. COMPLETED TASK EVENTS
    # --------------------------------------------------

    completed_logs = DevelopmentActivityLog.objects.filter(
        user_id__in=user_ids,
        action='STATUS_CHANGED',
        created_at__gte=start_dt,
        created_at__lt=end_dt
    )

    completed_by_user_date = {}

    for log in completed_logs:

        description = log.description or ''

        # Count transitions from an unfinished status to a completed status.
        transition = re.search(
            r'^Task status changed from [01]\s+to\s+(\d+)\b',
            description,
            re.IGNORECASE
        )
        if transition and int(transition.group(1)) not in (0, 1):

            local_event = timezone.localtime(
                log.created_at
            )

            report_day = local_event.date()

            if local_event.time() < time(REPORT_START_HOUR, 0):
                report_day -= timedelta(days=1)

            key = (
                log.user_id,
                report_day
            )

            completed_by_user_date.setdefault(
                key,
                set()
            ).add(log.dev_id)

   
    # --------------------------------------------------
    # 8. PROCESS ATTENDANCE BY USER AND REPORTING DAY
    # --------------------------------------------------

    daily_data = {}

    for attendance in attendance_records:

        user_id = attendance.user_id

        clock_in = attendance.clock_in

        # Maximum 8 hours from actual clock-in.
        max_end = clock_in + timedelta(hours=8)

        # Use actual clock-out, or current time.
        clock_out = attendance.clock_out or now

        # Never credit time beyond 8 hours from clock-in.
        effective_end = min(clock_out, max_end)

        cursor = max(clock_in, start_dt)
        session_end = min(effective_end, end_dt)

        if cursor >= session_end:
            continue

        # Get breaks for this attendance session.
        breaks = AttendanceBreak.objects.filter(
            attendance_id=attendance.id
        )

        break_intervals = []

        for br in breaks:

            break_start = br.break_start
            break_end = br.break_end or now

            # Break cannot extend beyond the effective attendance.
            break_start = max(break_start, clock_in)
            break_end = min(break_end, effective_end)

            if break_start < break_end:
                break_intervals.append((
                    break_start,
                    break_end
                ))

        # Split attendance at 9 AM reporting boundaries.
        while cursor < session_end:

            local_cursor = timezone.localtime(cursor)

            report_day = local_cursor.date()

            if local_cursor.time() < time(REPORT_START_HOUR, 0):
                report_day -= timedelta(days=1)

            day_start = timezone.make_aware(
                datetime.combine(
                    report_day,
                    time(REPORT_START_HOUR, 0)
                )
            )

            day_end = day_start + timedelta(days=1)

            segment_start = max(cursor, day_start)
            segment_end = min(session_end, day_end)

            if segment_start >= segment_end:
                break

            key = (user_id, report_day)

            if key not in daily_data:

                daily_data[key] = {
                    'user_id': user_id,
                    'date': report_day,
                    'attendance_intervals': [],
                    'break_intervals': [],
                    'active_intervals': [],
                    'first_clock_in': None,
                    'last_clock_out': None,
                    'has_open_session': False,
                }

            daily = daily_data[key]

            daily['attendance_intervals'].append(
                (segment_start, segment_end)
            )

            daily['break_intervals'].extend(
                intersect_intervals(
                    break_intervals,
                    [(segment_start, segment_end)]
                )
            )

            task_segment = intersect_intervals(
                task_intervals.get(user_id, []),
                [(segment_start, segment_end)]
            )

            daily['active_intervals'].extend(task_segment)

            # Actual clock-in only; do not create artificial 9 AM values.
            if day_start <= clock_in < day_end:

                if (
                    daily['first_clock_in'] is None
                    or clock_in < daily['first_clock_in']
                ):
                    daily['first_clock_in'] = clock_in

            # Actual clock-out or effective automatic cutoff.
            actual_end = effective_end

            if day_start <= actual_end < day_end:

                if (
                    daily['last_clock_out'] is None
                    or actual_end > daily['last_clock_out']
                ):
                    daily['last_clock_out'] = actual_end

            else:

                current_report_day = (
                    timezone.localtime(now).date()
                )

                if timezone.localtime(now).time() < time(REPORT_START_HOUR, 0):
                    current_report_day -= timedelta(days=1)

                if (
                    report_day == current_report_day
                    and segment_start <= now < segment_end
                ):
                    daily['has_open_session'] = True

            cursor = segment_end


    # A completion can occur without a clock-in on the reporting day.
    for user_id, report_day in completed_by_user_date:
        daily_data.setdefault((user_id, report_day), {
            'user_id': user_id,
            'date': report_day,
            'attendance_intervals': [],
            'break_intervals': [],
            'active_intervals': [],
            'first_clock_in': None,
            'last_clock_out': None,
            'has_open_session': False,
        })


    # --------------------------------------------------
    # 9. BUILD DAILY REPORT ROWS
    # --------------------------------------------------

    rows = []

    total_team_seconds = 0
    total_task_seconds = 0
    total_completed_tasks = 0

    for key, daily in daily_data.items():

        user_id = daily['user_id']
        report_day = daily['date']

        # Merge overlapping attendance sessions.
        attendance_intervals = merge_time_intervals(
            daily['attendance_intervals']
        )

        # Merge overlapping breaks.
        break_intervals = merge_time_intervals(
            daily['break_intervals']
        )

        # Deduct breaks.
        effective_intervals = subtract_intervals(
            attendance_intervals,
            break_intervals
        )

        # Maximum 8 hours of actual attendance per reporting day.
        effective_intervals = cap_daily_intervals(
            effective_intervals,
            max_seconds=DAILY_MAX_SECONDS
        )

        clocked_seconds = interval_seconds(
            effective_intervals
        )

        # Merge task intervals.
        active_intervals = merge_time_intervals(
            daily['active_intervals']
        )

        # Only task time inside credited attendance counts.
        active_intervals = intersect_intervals(
            active_intervals,
            effective_intervals
        )

        active_seconds = interval_seconds(
            active_intervals
        )

        productivity = round(
            (active_seconds / clocked_seconds) * 100,
            1
        ) if clocked_seconds else 0

        # One completed task counted once per user/reporting day.
        completed_tasks = len(
            completed_by_user_date.get(
                (user_id, report_day),
                set()
            )
        )

        total_team_seconds += clocked_seconds
        total_task_seconds += active_seconds
        total_completed_tasks += completed_tasks

        first_clock_in = daily['first_clock_in']
        last_clock_out = daily['last_clock_out']

        rows.append({

            'date': report_day.strftime('%d %b %Y'),

            'user_id': user_id,

            'team_member': user_names.get(
                user_id,
                f'User {user_id}'
            ),

            'clock_in': (
                format_clock(daily['first_clock_in'])
                if daily['first_clock_in']
                else ('Carry-over' if attendance_intervals else '—')
            ),

            'clock_out': (
                '—'
                if daily['has_open_session']
                else (
                    format_clock(daily['last_clock_out'])
                    if daily['last_clock_out']
                    else ('Carry-over' if attendance_intervals else '—')
                )
            ),

            'hours': format_duration(
                clocked_seconds
            ),

            'tasks_completed': completed_tasks,

            'productivity': min(
                productivity,
                100
            ),

            'in_progress': daily['has_open_session'],

            '_sort_date': report_day.isoformat(),
        })

    # --------------------------------------------------
    # 10. SORT AND SEARCH
    # --------------------------------------------------

    rows.sort(
        key=lambda row: (
            row['_sort_date'],
            row['team_member']
        ),
        reverse=True
    )

    for row in rows:
        row.pop('_sort_date', None)

    if search:

        search_lower = search.lower()

        rows = [
            row for row in rows
            if search_lower in row['team_member'].lower()
        ]

    # --------------------------------------------------
    # 11. KPI CALCULATIONS
    # --------------------------------------------------

    avg_productivity = round(
        (total_task_seconds / total_team_seconds) * 100,
        1
    ) if total_team_seconds else 0

    # Current reporting day starts at 9 AM.
    local_now = timezone.localtime(now)

    current_report_day = local_now.date()

    if local_now.time() < time(REPORT_START_HOUR, 0):
        current_report_day -= timedelta(days=1)

    today_start = timezone.make_aware(
        datetime.combine(
            current_report_day,
            time(REPORT_START_HOUR, 0)
        )
    )

    active_today = Attendance.objects.filter(
        user_id__in=user_ids,
        clock_out__isnull=True,
        clock_in__lte=now,
        clock_in__gte=now - timedelta(hours=8)
    ).values(
        'user_id'
    ).distinct().count()

    # --------------------------------------------------
    # 12. RESPONSE
    # --------------------------------------------------

    return JsonResponse({

        'status': True,

        'kpis': {

            'team_hours': round(
                total_team_seconds / 3600,
                1
            ),

            'tasks_closed': total_completed_tasks,

            'avg_productivity': avg_productivity,

            'active_today': active_today,

            'team_size': len(user_ids),
        },

        'team_members': [

            {
                'id': user_id,
                'name': user_names.get(
                    user_id,
                    f'User {user_id}'
                )
            }

            for user_id in user_ids
        ],

        'rows': rows,

        'total_records': len(rows),

        'date_range': {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat(),
        }
    })


@login_required
@require_GET
def summary_api(request):

    now = timezone.now()
    local_now = timezone.localtime(now)
    today = local_now.date()

    REPORT_START_HOUR = 9
    DAILY_MAX_SECONDS = 8 * 3600

    # --------------------------------------------------
    # 1. GET PERIOD
    # --------------------------------------------------

    period = request.GET.get('period', 'daily').strip().lower()

    if period not in ('daily', 'weekly', 'monthly'):
        return JsonResponse({
            'status': False,
            'message': 'Invalid period.'
        }, status=400)

    # Reporting day starts at 9 AM.
    current_report_day = today

    if local_now.time() < time(REPORT_START_HOUR, 0):
        current_report_day -= timedelta(days=1)

    if period == 'daily':

        start_date = current_report_day
        end_date = current_report_day

        previous_start = start_date - timedelta(days=1)
        previous_end = previous_start

    elif period == 'weekly':

        end_date = current_report_day
        start_date = end_date - timedelta(days=6)

        previous_end = start_date - timedelta(days=1)
        previous_start = previous_end - timedelta(days=6)

    else:

        # Current calendar month.
        start_date = current_report_day.replace(day=1)

        if current_report_day.month == 12:
            next_month = current_report_day.replace(
                year=current_report_day.year + 1,
                month=1,
                day=1
            )
        else:
            next_month = current_report_day.replace(
                month=current_report_day.month + 1,
                day=1
            )

        end_date = current_report_day

        # Previous calendar month.
        previous_end = start_date - timedelta(days=1)
        previous_start = previous_end.replace(day=1)

    # --------------------------------------------------
    # 2. TEAM PERMISSIONS
    # --------------------------------------------------

    team_role = MasterAdminTeamRole.objects.filter(
        user_id=request.user.pk,
        is_active=True
    ).first()

    if not team_role:
        return JsonResponse({
            'status': False,
            'message': 'Access denied.'
        }, status=403)

    if team_role.role in ('SUPER_ADMIN', 'ADMIN'):

        if not has_permission(
            request.user.pk,
            'development_report_team'
        ):
            return JsonResponse({
                'status': False,
                'message': 'Permission denied.'
            }, status=403)

    elif team_role.role == 'DEVELOPER':

        if not has_permission(
            request.user.pk,
            'development_report_own'
        ):
            return JsonResponse({
                'status': False,
                'message': 'Permission denied.'
            }, status=403)

    else:

        return JsonResponse({
            'status': False,
            'message': 'Access denied.'
        }, status=403)

    # --------------------------------------------------
    # 3. TEAM MEMBERS
    # --------------------------------------------------

    if team_role.role == 'DEVELOPER':

        user_ids = [request.user.pk]

    else:

        user_ids = list(
            MasterAdminTeamRole.objects.filter(
                is_active=True
            ).values_list(
                'user_id',
                flat=True
            )
        )

    user_records = Users.objects.filter(
        id__in=user_ids
    ).values(
        'id',
        'first_name',
        'last_name'
    )

    user_names = {}

    for user in user_records:

        user_names[user['id']] = (
            f"{user['first_name']} {user['last_name']}"
        ).strip()

    role_records = MasterAdminTeamRole.objects.filter(
        user_id__in=user_ids
    ).values(
        'user_id',
        'display_name'
    )

    for role in role_records:

        if role['display_name']:
            user_names[role['user_id']] = role['display_name']

    # --------------------------------------------------
    # 4. PERIOD CALCULATION HELPER
    # --------------------------------------------------

    def calculate_period(period_start, period_end):

        # 9 AM on first reporting date.
        start_dt = timezone.make_aware(
            datetime.combine(
                period_start,
                time(REPORT_START_HOUR, 0)
            )
        )

        # 9 AM after last reporting date.
        end_dt = timezone.make_aware(
            datetime.combine(
                period_end + timedelta(days=1),
                time(REPORT_START_HOUR, 0)
            )
        )

        # Do not calculate future time.
        calculation_end = min(end_dt, now)

        if calculation_end <= start_dt:

            return {
                'hours_seconds': 0,
                'task_seconds': 0,
                'tasks_completed': 0,
                'instant_fixes': 0,
                'team': {},
                'completed_events': []
            }

        # Auto-close expired attendance sessions.
        close_expired_attendance(
            user_ids=user_ids,
            now=now
        )

        # --------------------------------------------------
        # ATTENDANCE RECORDS
        # --------------------------------------------------

        attendance_records = Attendance.objects.filter(
            user_id__in=user_ids,
            clock_in__lt=calculation_end
        ).filter(
            Q(clock_out__isnull=True) |
            Q(clock_out__gt=start_dt)
        ).order_by('clock_in')

        # --------------------------------------------------
        # TASK TIMER INTERVALS
        # --------------------------------------------------

        task_intervals = get_task_active_intervals(
            user_ids,
            start_dt,
            calculation_end
        )

        # --------------------------------------------------
        # COMPLETED TASK EVENTS
        # --------------------------------------------------

        completed_logs = DevelopmentActivityLog.objects.filter(
            user_id__in=user_ids,
            action='STATUS_CHANGED',
            created_at__gte=start_dt,
            created_at__lt=calculation_end
        )

        completed_by_user_date = defaultdict(set)
        completed_events = []

        for log in completed_logs:

            description = log.description or ''

            if not re.search(
                r'\bto\s*3\b',
                description,
                re.IGNORECASE
            ):
                continue

            local_event = timezone.localtime(log.created_at)

            report_day = local_event.date()

            if local_event.time() < time(REPORT_START_HOUR, 0):
                report_day -= timedelta(days=1)

            completed_by_user_date[
                (log.user_id, report_day)
            ].add(log.dev_id)

            completed_events.append({
                'user_id': log.user_id,
                'dev_id': log.dev_id,
                'date': report_day,
                'datetime': local_event
            })

        # --------------------------------------------------
        # ATTENDANCE BY USER / REPORTING DAY
        # --------------------------------------------------

        daily_data = {}

        for attendance in attendance_records:

            user_id = attendance.user_id

            clock_in = attendance.clock_in

            # Maximum 8 hours from actual clock-in.
            max_end = clock_in + timedelta(hours=8)

            clock_out = attendance.clock_out or now

            effective_end = min(
                clock_out,
                max_end,
                calculation_end
            )

            cursor = max(clock_in, start_dt)

            if cursor >= effective_end:
                continue

            # Get attendance breaks.
            breaks = AttendanceBreak.objects.filter(
                attendance_id=attendance.id
            )

            break_intervals = []

            for br in breaks:

                break_start = br.break_start
                break_end = br.break_end or now

                if break_start < break_end:

                    break_intervals.append((
                        break_start,
                        min(break_end, calculation_end)
                    ))

            # Split into 9 AM reporting days.
            while cursor < effective_end:

                local_cursor = timezone.localtime(cursor)

                report_day = local_cursor.date()

                if local_cursor.time() < time(REPORT_START_HOUR, 0):
                    report_day -= timedelta(days=1)

                day_start = timezone.make_aware(
                    datetime.combine(
                        report_day,
                        time(REPORT_START_HOUR, 0)
                    )
                )

                day_end = day_start + timedelta(days=1)

                segment_start = max(cursor, day_start)

                segment_end = min(
                    effective_end,
                    day_end
                )

                if segment_start >= segment_end:
                    break

                key = (user_id, report_day)

                if key not in daily_data:

                    daily_data[key] = {
                        'attendance': [],
                        'breaks': [],
                        'tasks': []
                    }

                daily = daily_data[key]

                daily['attendance'].append((
                    segment_start,
                    segment_end
                ))

                daily['breaks'].extend(
                    break_intervals
                )

                task_segment = intersect_intervals(
                    task_intervals.get(user_id, []),
                    [(segment_start, segment_end)]
                )

                daily['tasks'].extend(task_segment)

                cursor = segment_end

        # --------------------------------------------------
        # CALCULATE TEAM AND USER TOTALS
        # --------------------------------------------------

        total_hours_seconds = 0
        total_task_seconds = 0
        total_completed_tasks = 0

        team = {}

        for user_id in user_ids:

            team[user_id] = {
                'user_id': user_id,
                'name': user_names.get(
                    user_id,
                    f'User {user_id}'
                ),
                'hours_seconds': 0,
                'task_seconds': 0,
                'tasks_completed': 0,
                'productivity': 0
            }

        for key, daily in daily_data.items():

            user_id, report_day = key

            # Merge attendance.
            attendance_intervals = merge_time_intervals(
                daily['attendance']
            )

            # Merge breaks.
            break_intervals = merge_time_intervals(
                daily['breaks']
            )

            # Deduct breaks.
            effective_intervals = subtract_intervals(
                attendance_intervals,
                break_intervals
            )

            # Maximum 8 hours per reporting day.
            effective_intervals = cap_daily_intervals(
                effective_intervals,
                max_seconds=DAILY_MAX_SECONDS
            )

            clocked_seconds = interval_seconds(
                effective_intervals
            )

            # Task timer intervals.
            active_intervals = merge_time_intervals(
                daily['tasks']
            )

            active_intervals = intersect_intervals(
                active_intervals,
                effective_intervals
            )

            active_seconds = interval_seconds(
                active_intervals
            )

            # Completed tasks for this user/day.
            completed_tasks = len(
                completed_by_user_date.get(
                    (user_id, report_day),
                    set()
                )
            )

            team[user_id]['hours_seconds'] += clocked_seconds
            team[user_id]['task_seconds'] += active_seconds
            team[user_id]['tasks_completed'] += completed_tasks

            total_hours_seconds += clocked_seconds
            total_task_seconds += active_seconds
            total_completed_tasks += completed_tasks

        # --------------------------------------------------
        # INDIVIDUAL PRODUCTIVITY
        # --------------------------------------------------

        for user_id, member in team.items():

            member['productivity'] = round(
                (
                    member['task_seconds'] /
                    member['hours_seconds']
                ) * 100,
                1
            ) if member['hours_seconds'] else 0

        # --------------------------------------------------
        # INSTANT FIXES
        # --------------------------------------------------

        completed_task_ids = set()

        for event in completed_events:
            completed_task_ids.add(event['dev_id'])

        instant_task_ids = set(
            Development.objects.filter(
                id__in=completed_task_ids,
                type='INSTANT'
            ).values_list(
                'id',
                flat=True
            )
        )

        instant_fixes = len(instant_task_ids)

        # --------------------------------------------------
        # RESPONSE DATA
        # --------------------------------------------------

        return {
            'hours_seconds': total_hours_seconds,
            'task_seconds': total_task_seconds,
            'tasks_completed': total_completed_tasks,
            'instant_fixes': instant_fixes,
            'team': team,
            'completed_events': completed_events
        }

    # --------------------------------------------------
    # 5. CALCULATE CURRENT PERIOD
    # --------------------------------------------------

    current = calculate_period(
        start_date,
        end_date
    )

    # --------------------------------------------------
    # 6. CALCULATE PREVIOUS PERIOD
    # --------------------------------------------------

    previous = calculate_period(
        previous_start,
        previous_end
    )

    # --------------------------------------------------
    # 7. KPI CALCULATIONS
    # --------------------------------------------------

    hours_logged = current['hours_seconds'] / 3600

    tasks_completed = current['tasks_completed']

    avg_productivity = round(
        (
            current['task_seconds'] /
            current['hours_seconds']
        ) * 100,
        1
    ) if current['hours_seconds'] else 0

    instant_fixes = current['instant_fixes']

    previous_hours = previous['hours_seconds'] / 3600

    previous_tasks = previous['tasks_completed']

    previous_productivity = round(
        (
            previous['task_seconds'] /
            previous['hours_seconds']
        ) * 100,
        1
    ) if previous['hours_seconds'] else 0

    previous_fixes = previous['instant_fixes']

    # Percentage change.
    def percentage_change(current_value, previous_value):

        if previous_value == 0:
            return None

        return round(
            (
                (current_value - previous_value) /
                previous_value
            ) * 100,
            1
        )

    trends = {
        'hours': percentage_change(
            hours_logged,
            previous_hours
        ),

        'tasks': percentage_change(
            tasks_completed,
            previous_tasks
        ),

        # Productivity difference in percentage points.
        'productivity': round(
            avg_productivity - previous_productivity,
            1
        ),

        # Absolute change, not percentage.
        'instant_fixes': (
            instant_fixes - previous_fixes
        )
    }

    # --------------------------------------------------
    # 8. PER-PERSON BREAKDOWN AND TREND
    # --------------------------------------------------

    team_rows = []

    for user_id, member in current['team'].items():

        previous_member = previous['team'].get(
            user_id,
            {}
        )

        previous_member_productivity = previous_member.get(
            'productivity',
            0
        )

        if previous_member.get('hours_seconds', 0) == 0:

            trend = 'new'
            productivity_difference = None

        else:

            productivity_difference = round(
                member['productivity'] -
                previous_member['productivity'],
                1
            )

            if productivity_difference >= 5:
                trend = 'improving'

            elif productivity_difference <= -5:
                trend = 'declining'

            else:
                trend = 'steady'

        seconds = member['hours_seconds']

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60

        team_rows.append({

            'user_id': user_id,

            'name': member['name'],

            'hours': f'{hours}h {minutes:02d}m',

            'hours_decimal': round(
                seconds / 3600,
                2
            ),

            'tasks_completed': member['tasks_completed'],

            'productivity': member['productivity'],

            'trend': trend,

            'productivity_change': productivity_difference
        })

    team_rows.sort(
        key=lambda row: row['hours_decimal'],
        reverse=True
    )

    # --------------------------------------------------
    # 9. CHART DATA
    # --------------------------------------------------

    chart_data = []

    if period == 'daily':

        # 9 AM to 8 AM next reporting day.
        for offset in range(24):

            hour = (REPORT_START_HOUR + offset) % 24

            label = datetime.strptime(
                str(hour),
                '%H'
            ).strftime('%I %p')

            chart_data.append({
                'label': label,
                'value': 0
            })

        for event in current['completed_events']:

            hour = event['datetime'].hour

            if hour >= REPORT_START_HOUR:
                index = hour - REPORT_START_HOUR
            else:
                index = (24 - REPORT_START_HOUR) + hour

            chart_data[index]['value'] += 1

        chart_title = 'Tasks completed — today by hour'

    else:

        date_cursor = start_date

        while date_cursor <= end_date:

            chart_data.append({
                'date': date_cursor.isoformat(),
                'label': date_cursor.strftime(
                    '%d %b' if period == 'monthly' else '%a'
                ),
                'value': 0
            })

            date_cursor += timedelta(days=1)

        chart_lookup = {
            item['date']: item
            for item in chart_data
        }

        for event in current['completed_events']:

            event_date = event['date'].isoformat()

            if event_date in chart_lookup:
                chart_lookup[event_date]['value'] += 1

        if period == 'weekly':
            chart_title = 'Tasks completed — last 7 days'
        else:
            chart_title = 'Tasks completed — this month'

    # --------------------------------------------------
    # 10. FINAL RESPONSE
    # --------------------------------------------------

    return JsonResponse({

        'status': True,

        'period': period,

        'date_range': {
            'start_date': start_date.isoformat(),
            'end_date': end_date.isoformat()
        },

        'kpis': {

            'hours_logged': round(
                hours_logged,
                1
            ),

            'tasks_completed': tasks_completed,

            'avg_productivity': avg_productivity,

            'instant_fixes_closed': instant_fixes
        },

        'trends': trends,

        'chart_title': chart_title,

        'chart': chart_data,

        'team': team_rows

    })


@login_required
def weekly_meetings_api(request):
    try:
        meeting_status = request.GET.get('status', 'upcoming').lower()
        search = request.GET.get('search', '').strip()
        host_id = request.GET.get('host_id', '').strip()

        if meeting_status not in ['upcoming', 'completed', 'all']:
            return JsonResponse({
                'status': False,
                'message': 'Invalid meeting status.'
            }, status=400)

        # Base meeting query
        meetings_query = WeeklyMeeting.objects.all()

        now = timezone.now()

        if meeting_status == 'upcoming':
            meetings_query = meetings_query.filter(
                is_completed=0,
                start_date__gte=now
            )

        elif meeting_status == 'completed':
            meetings_query = meetings_query.filter(
                is_completed=1
            )

        # Host filter
        if host_id:
            try:
                meetings_query = meetings_query.filter(
                    user_id=int(host_id)
                )
            except ValueError:
                return JsonResponse({
                    'status': False,
                    'message': 'Invalid host ID.'
                }, status=400)

        # Search meeting title and host name
        if search:
            matching_users = Users.objects.filter(
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search)
            ).values_list('id', flat=True)

            meetings_query = meetings_query.filter(
                Q(title__icontains=search) |
                Q(user_id__in=matching_users)
            )

        # Ordering
        if meeting_status == 'upcoming':
            meetings_query = meetings_query.order_by(
                'start_date', 'id'
            )
        else:
            meetings_query = meetings_query.order_by(
                '-start_date', '-id'
            )

        meetings = list(meetings_query.values(
            'id',
            'user_id',
            'title',
            'invited_users',
            'start_date',
            'end_date',
            'duration',
            'is_completed',
            'start_time',
            'created'
        ))

        if not meetings:
            return JsonResponse({
                'status': True,
                'total': 0,
                'hosts': [],
                'meetings': []
            })

        # Collect all required user IDs
        user_ids = set()

        for meeting in meetings:
            user_ids.add(meeting['user_id'])

            invited = meeting['invited_users'] or ''

            for value in invited.split(','):
                value = value.strip()

                if value.isdigit():
                    user_ids.add(int(value))

        # Fetch users in one query
        users = Users.objects.filter(
            id__in=user_ids
        ).values(
            'id',
            'first_name',
            'last_name',
            'user_img'
        )

        user_map = {}

        for user in users:
            first_name = (user['first_name'] or '').strip()
            last_name = (user['last_name'] or '').strip()

            name = f"{first_name} {last_name}".strip()

            initials = ''.join(
                part[0].upper()
                for part in name.split()
                if part
            )[:2]

            user_map[user['id']] = {
                'id': user['id'],
                'name': name or 'Unknown User',
                'initials': initials or 'U',
                'image': (
                    f"{settings.DO_SPACES_CDN_ENDPOINT.rstrip('/')}/"
                    f"{settings.DO_SPACES_BUCKET}/{user['user_img'].lstrip('/')}"
                    if user['user_img'] else None
                )
            }

        # Topic counts for all meetings
        meeting_ids = [m['id'] for m in meetings]

        topic_stats = MeetingPoints.objects.filter(
            meeting_id__in=meeting_ids
        ).values(
            'meeting_id'
        ).annotate(
            total_topics=Count('id'),
            completed_topics=Count(
                'id',
                filter=Q(status=1)
            )
        )

        topic_map = {
            item['meeting_id']: item
            for item in topic_stats
        }

        # Build host dropdown
        hosts_map = {}

        for meeting in meetings:
            host = user_map.get(meeting['user_id'])

            if host:
                hosts_map[host['id']] = host

        hosts = sorted(
            hosts_map.values(),
            key=lambda x: x['name'].lower()
        )

        # Build response
        result = []

        for meeting in meetings:
            meeting_id = meeting['id']

            host = user_map.get(
                meeting['user_id'],
                {
                    'id': meeting['user_id'],
                    'name': 'Unknown User',
                    'initials': 'U',
                    'image': None
                }
            )

            # Invited members
            invited_members = []
            invited = meeting['invited_users'] or ''

            for value in invited.split(','):
                value = value.strip()

                if not value.isdigit():
                    continue

                invited_user = user_map.get(int(value))

                if invited_user:
                    invited_members.append(invited_user)

            # Topic progress
            stats = topic_map.get(meeting_id, {})

            total_topics = stats.get('total_topics', 0)
            completed_topics = stats.get('completed_topics', 0)

            progress = (
                round((completed_topics / total_topics) * 100)
                if total_topics else 0
            )

            title = (meeting['title'] or '').strip()

            result.append({
                'id': meeting_id,
                'title': title or 'Weekly Sync',
                'host': host,
                'invited_members': invited_members,
                'start_date': (
                    timezone.localtime(meeting['start_date']).strftime(
                        '%d %b %Y'
                    ) if meeting['start_date'] else None
                ),
                'start_time': (
                    timezone.localtime(meeting['start_date']).strftime(
                        '%I:%M %p'
                    ) if meeting['start_date'] else None
                ),
                'end_date': (
                    timezone.localtime(meeting['end_date']).strftime(
                        '%d %b %Y %I:%M %p'
                    ) if meeting['end_date'] else None
                ),
                'duration': meeting['duration'],
                'is_completed': bool(meeting['is_completed']),
                'total_topics': total_topics,
                'completed_topics': completed_topics,
                'pending_topics': total_topics - completed_topics,
                'progress': progress
            })

        return JsonResponse({
            'status': True,
            'total': len(result),
            'hosts': hosts,
            'meetings': result
        })

    except Exception as e:
        import logging
        logging.exception('Weekly meetings API error')

        return JsonResponse({
            'status': False,
            'message': 'Unable to load meetings.'
        }, status=500)


@login_required
def weekly_meeting_detail_api(request, meeting_id):
    try:
        # Get meeting
        meeting = WeeklyMeeting.objects.filter(
            id=meeting_id
        ).first()

        if not meeting:
            return JsonResponse({
                'status': False,
                'message': 'Meeting not found.'
            }, status=404)

        # Parse invited users
        invited_ids = []

        for value in (meeting.invited_users or '').split(','):
            value = value.strip()
            if value.isdigit():
                invited_ids.append(int(value))

        # Get topics
        topics = list(
            MeetingPoints.objects.filter(
                meeting_id=meeting_id
            ).order_by('id').values(
                'id',
                'meeting_id',
                'topic',
                'action',
                'user_id',
                'assign',
                'status',
                'created'
            )
        )

        # Collect all user IDs
        user_ids = set(invited_ids)
        user_ids.add(meeting.user_id)

        for topic in topics:
            if topic['user_id']:
                user_ids.add(topic['user_id'])

            for value in (topic['assign'] or '').split(','):
                value = value.strip()
                if value.isdigit():
                    user_ids.add(int(value))

        # Fetch users
        users = Users.objects.filter(
            id__in=user_ids
        ).values(
            'id',
            'first_name',
            'last_name',
            'user_img'
        )

        user_map = {}

        for user in users:
            first = (user['first_name'] or '').strip()
            last = (user['last_name'] or '').strip()
            name = f"{first} {last}".strip()

            initials = ''.join(
                part[0].upper()
                for part in name.split()
            )[:2]

            user_map[user['id']] = {
                'id': user['id'],
                'name': name or 'Unknown User',
                'initials': initials or 'U',
                'image': (
                    f"{settings.DO_SPACES_CDN_ENDPOINT.rstrip('/')}/"
                    f"{settings.DO_SPACES_BUCKET}/{user['user_img'].lstrip('/')}"
                    if user['user_img'] else None
                )
            }

        # Host
        host = user_map.get(
            meeting.user_id,
            {
                'id': meeting.user_id,
                'name': 'Unknown User',
                'initials': 'U',
                'image': None
            }
        )

        # Invited members
        invited_members = [
            user_map[user_id]
            for user_id in dict.fromkeys(invited_ids)
            if user_id in user_map
        ]

        # Format topics
        topic_result = []

        for topic in topics:
            assigned_ids = []

            for value in (topic['assign'] or '').split(','):
                value = value.strip()
                if value.isdigit():
                    assigned_ids.append(int(value))

            assigned_members = [
                user_map[user_id]
                for user_id in dict.fromkeys(assigned_ids)
                if user_id in user_map
            ]

            creator = user_map.get(
                topic['user_id'],
                {
                    'id': topic['user_id'],
                    'name': 'Unknown User',
                    'initials': 'U',
                    'image': None
                }
            )

            topic_result.append({
                'id': topic['id'],
                'topic': topic['topic'] or '',
                'action': topic['action'] or '',
                'creator': creator,
                'assigned_members': assigned_members,
                'status': topic['status'],
                'is_completed': topic['status'] == 1,
                'created': (
                    timezone.localtime(
                        topic['created']
                    ).strftime('%d %b, %I:%M %p')
                    if topic['created'] else None
                ),
                'files_count': 0
            })

        total_topics = len(topic_result)
        completed_topics = sum(
            1 for topic in topic_result
            if topic['is_completed']
        )

        return JsonResponse({
            'status': True,
            'meeting': {
                'id': meeting.id,
                'title': (meeting.title or '').strip() or 'Weekly Sync',
                'host': host,
                'start_date': (
                    timezone.localtime(
                        meeting.start_date
                    ).strftime('%d %b %Y')
                    if meeting.start_date else None
                ),
                'start_time': (
                    timezone.localtime(
                        meeting.start_date
                    ).strftime('%I:%M %p')
                    if meeting.start_date else None
                ),
                'end_date': (
                    timezone.localtime(
                        meeting.end_date
                    ).strftime('%d %b %Y %I:%M %p')
                    if meeting.end_date else None
                ),
                'duration': meeting.duration,
                'is_completed': bool(meeting.is_completed),
                'invited_members': invited_members,
                'total_topics': total_topics,
                'completed_topics': completed_topics,
                'pending_topics': total_topics - completed_topics,
                'topics': topic_result
            }
        })

    except Exception:
        import logging
        logging.exception('Weekly meeting detail API error')

        return JsonResponse({
            'status': False,
            'message': 'Unable to load meeting details.'
        }, status=500)

    
@login_required
def weekly_meeting_users_api(request):
    try:
        users = Users.objects.filter(
            active=1,
            user_type=0
        ).values(
            'id',
            'first_name',
            'last_name',
            'user_img'
        ).order_by('first_name')

        result = []

        for user in users:
            first = (user['first_name'] or '').strip()
            last = (user['last_name'] or '').strip()
            name = f"{first} {last}".strip()

            image = None

            if user['user_img']:
                image = (
                    f"{settings.DO_SPACES_CDN_ENDPOINT.rstrip('/')}/"
                    f"{settings.DO_SPACES_BUCKET}/"
                    f"{user['user_img'].lstrip('/')}"
                )

            result.append({
                'id': user['id'],
                'name': name or 'Unknown User',
                'initials': ''.join(
                    part[0].upper()
                    for part in name.split()
                )[:2] or 'U',
                'image': image
            })

        return JsonResponse({
            'status': True,
            'users': result
        })

    except Exception:
        import logging
        logging.exception('Weekly meeting users API error')

        return JsonResponse({
            'status': False,
            'message': 'Unable to load team members.'
        }, status=500)


@login_required
def create_weekly_meeting_api(request):
    if request.method != 'POST':
        return JsonResponse({
            'status': False,
            'message': 'POST method required.'
        }, status=405)

    try:
        data = json.loads(request.body)

        title = str(data.get('title', '')).strip()
        meeting_date = str(data.get('date', '')).strip()
        meeting_time = str(data.get('time', '')).strip()
        invited_users = data.get('invited_users', [])

        if not title:
            return JsonResponse({
                'status': False,
                'message': 'Meeting title is required.'
            }, status=400)

        if not meeting_date or not meeting_time:
            return JsonResponse({
                'status': False,
                'message': 'Meeting date and time are required.'
            }, status=400)

        if not isinstance(invited_users, list):
            return JsonResponse({
                'status': False,
                'message': 'Invalid invited users.'
            }, status=400)

        # Validate date and time
        try:
            scheduled_datetime = datetime.strptime(
                f'{meeting_date} {meeting_time}',
                '%Y-%m-%d %H:%M'
            )

            scheduled_datetime = timezone.make_aware(
                scheduled_datetime,
                timezone.get_current_timezone()
            )

        except ValueError:
            return JsonResponse({
                'status': False,
                'message': 'Invalid meeting date or time.'
            }, status=400)

        # Validate logged-in user
        host_id = request.user.id

        if not host_id:
            return JsonResponse({
                'status': False,
                'message': 'Unable to identify meeting host.'
            }, status=401)

        # Validate invited user IDs
        try:
            invited_ids = list(dict.fromkeys(
                int(user_id) for user_id in invited_users
            ))
        except (ValueError, TypeError):
            return JsonResponse({
                'status': False,
                'message': 'Invalid invited user IDs.'
            }, status=400)

        if host_id in invited_ids:
            invited_ids.remove(host_id)

        if invited_ids:
            valid_ids = set(
                Users.objects.filter(
                    id__in=invited_ids,
                    active=1,
                    user_type=0
                ).values_list('id', flat=True)
            )

            invalid_ids = set(invited_ids) - valid_ids

            if invalid_ids:
                return JsonResponse({
                    'status': False,
                    'message': 'One or more invited users are invalid or inactive.',
                    'invalid_user_ids': list(invalid_ids)
                }, status=400)

        invited_string = ','.join(
            str(user_id) for user_id in invited_ids
        )

        # Create meeting
        with transaction.atomic():
            meeting = WeeklyMeeting.objects.create(
                user_id=host_id,
                title=title,
                invited_users=invited_string,
                start_date=scheduled_datetime,
                start_time=None,
                end_date=None,
                duration=None,
                is_completed=0,
                created=timezone.now()
            )

        return JsonResponse({
            'status': True,
            'message': 'Meeting scheduled successfully.',
            'meeting_id': meeting.id
        }, status=201)

    except json.JSONDecodeError:
        return JsonResponse({
            'status': False,
            'message': 'Invalid JSON request.'
        }, status=400)

    except Exception:
        import logging
        logging.exception('Create weekly meeting API error')

        return JsonResponse({
            'status': False,
            'message': 'Unable to schedule meeting.'
        }, status=500)

@login_required
def create_meeting_topic_api(request):
    if request.method != 'POST':
        return JsonResponse({
            'status': False,
            'message': 'Only POST method is allowed.'
        }, status=405)

    try:
        data = json.loads(request.body or '{}')

        meeting_id = data.get('meeting_id')
        topic = (data.get('topic') or '').strip()
        action = (data.get('action') or '').strip()
        assigned_users = data.get('assigned_users', [])

        if not meeting_id:
            return JsonResponse({
                'status': False,
                'message': 'Meeting ID is required.'
            }, status=400)

        if not topic:
            return JsonResponse({
                'status': False,
                'message': 'Please enter a topic.'
            }, status=400)

        if not isinstance(assigned_users, list):
            return JsonResponse({
                'status': False,
                'message': 'Assigned users must be a list.'
            }, status=400)

        meeting = WeeklyMeeting.objects.filter(id=meeting_id).first()

        if not meeting:
            return JsonResponse({
                'status': False,
                'message': 'Meeting not found.'
            }, status=404)

        # Validate assigned team members
        assigned_ids = []

        if assigned_users:
            valid_users = Users.objects.filter(
                id__in=assigned_users,
                active=1,
                user_type=0
            ).values_list('id', flat=True)

            valid_ids = {str(user_id) for user_id in valid_users}

            for user_id in assigned_users:
                if str(user_id) not in valid_ids:
                    return JsonResponse({
                        'status': False,
                        'message': 'One or more assigned users are invalid.'
                    }, status=400)

                if str(user_id) not in assigned_ids:
                    assigned_ids.append(str(user_id))

        meeting_topic = MeetingPoints.objects.create(
            meeting_id=meeting.id,
            topic=topic,
            action=action,
            user_id=request.user.id,
            assign=','.join(assigned_ids),
            status=0,
            created=timezone.now()
        )

        return JsonResponse({
            'status': True,
            'message': 'Topic added successfully.',
            'topic': {
                'id': meeting_topic.id,
                'meeting_id': meeting.id,
                'topic': meeting_topic.topic,
                'action': meeting_topic.action,
                'assign': meeting_topic.assign,
                'status': meeting_topic.status
            }
        })

    except json.JSONDecodeError:
        return JsonResponse({
            'status': False,
            'message': 'Invalid JSON request.'
        }, status=400)

    except Exception as e:
        return JsonResponse({
            'status': False,
            'message': str(e)
        }, status=500)
