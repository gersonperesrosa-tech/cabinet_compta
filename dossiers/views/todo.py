"""Liste de tâches."""

import calendar
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from ..models import SubTask, Todo


# ----------------------------------------------------
#   TO DO LIST
# ----------------------------------------------------


@login_required
def todo_list(request):
    user = request.user
    today = date.today()
    tomorrow = today + timedelta(days=1)

    todos = Todo.objects.filter(user=user).order_by('due_date', 'priority')

    context = {
        "today_tasks": todos.filter(due_date=today, done=False),
        "tomorrow_tasks": todos.filter(due_date=tomorrow, done=False),
        "upcoming_tasks": todos.filter(due_date__gt=tomorrow, done=False),
        "no_date_tasks": todos.filter(due_date__isnull=True, done=False),
        "overdue_tasks": todos.filter(due_date__lt=today, done=False),
        "completed_tasks": todos.filter(done=True).order_by('-completed_at'),
    }

    return render(request, "todo/todo_list.html", context)


@login_required
def todo_add(request):
    if request.method == "POST":
        title = request.POST.get("title")
        description = request.POST.get("description", "")
        priority = request.POST.get("priority", "normal")
        due_date = request.POST.get("due_date") or None
        reminder_date = request.POST.get("reminder_date") or None

        recurrence_type = request.POST.get("recurrence_type", "none")
        recurrence_day = request.POST.get("recurrence_day") or None

        Todo.objects.create(
            user=request.user,
            title=title,
            description=description,
            priority=priority,
            due_date=due_date,
            reminder_date=reminder_date,
            recurrence_type=recurrence_type,
            recurrence_day=recurrence_day,
        )

        return redirect("todo_list")

    return redirect("todo_list")


@login_required
def todo_edit(request, todo_id):
    todo = get_object_or_404(Todo, id=todo_id, user=request.user)

    if request.method == "POST":
        todo.title = request.POST.get("title")
        todo.description = request.POST.get("description", "")
        todo.priority = request.POST.get("priority", "normal")
        todo.due_date = request.POST.get("due_date") or None
        todo.reminder_date = request.POST.get("reminder_date") or None
        todo.save()

        return redirect("todo_list")

    return render(request, "todo/todo_edit.html", {"todo": todo})


@login_required
@require_POST
def todo_toggle(request, todo_id):
    todo = get_object_or_404(Todo, id=todo_id, user=request.user)

    todo.done = not todo.done

    if todo.done:
        todo.completed_at = timezone.now()

        # -----------------------------------------
        #   GÉNÉRATION DE LA PROCHAINE TÂCHE
        # -----------------------------------------
        if todo.recurrence_type != "none" and todo.due_date:

            # 1) Tous les 1er du mois
            if todo.recurrence_type == "monthly_first":
                next_due = (todo.due_date + relativedelta(months=1)).replace(day=1)

            # 2) Tous les mois le jour choisi
            elif todo.recurrence_type == "monthly_day":
                day = int(todo.recurrence_day or todo.due_date.day)
                next_month = todo.due_date + relativedelta(months=1)

                # On ajuste si le mois n'a pas assez de jours
                last_day = calendar.monthrange(next_month.year, next_month.month)[1]
                next_due = next_month.replace(day=min(day, last_day))

            # Création de la nouvelle tâche
            Todo.objects.create(
                user=todo.user,
                title=todo.title,
                description=todo.description,
                priority=todo.priority,
                due_date=next_due,
                recurrence_type=todo.recurrence_type,
                recurrence_day=todo.recurrence_day,
            )

    else:
        todo.completed_at = None

    todo.save()
    return redirect("todo_list")


@login_required
@require_POST
def todo_delete(request, todo_id):
    todo = get_object_or_404(Todo, id=todo_id, user=request.user)
    todo.delete()
    return redirect("todo_list")


@login_required
def subtask_add(request, todo_id):
    todo = get_object_or_404(Todo, id=todo_id, user=request.user)

    if request.method == "POST":
        title = request.POST.get("title")
        SubTask.objects.create(todo=todo, title=title)

    return redirect("todo_list")


@login_required
@require_POST
def subtask_toggle(request, subtask_id):
    subtask = get_object_or_404(SubTask, id=subtask_id, todo__user=request.user)
    subtask.done = not subtask.done
    subtask.save()
    return redirect("todo_list")


@login_required
def todo_completed(request):
    completed_tasks = Todo.objects.filter(
        user=request.user,
        done=True
    ).order_by('-completed_at')

    return render(request, "todo/todo_completed.html", {
        "completed_tasks": completed_tasks
    })


@login_required
def todo_delete_multiple(request):
    if request.method == "POST":
        ids = request.POST.getlist("task_ids")
        Todo.objects.filter(id__in=ids, user=request.user).delete()

    return redirect("todo_completed")
