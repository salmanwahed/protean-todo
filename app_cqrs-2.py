from datetime import datetime

from protean import Domain, handle
from protean.core.command import BaseCommand
from protean.core.command_handler import BaseCommandHandler
from protean.core.event import BaseEvent
from protean.core.projection import BaseProjection
from protean.core.projector import on
from protean.fields import String, DateTime, Boolean, Auto
from protean.utils.globals import current_domain

domain = Domain(
    name="TodoApp",
    config={
        "databases": {
            "default": {
                "provider": "sqlite",
                "database_uri": "sqlite:///todo-cqrs.db"
            }
        }
    },
)

# -------------------------------------------------------------------
# Commands
# -------------------------------------------------------------------

@domain.command(part_of="TodoItem")
class CreateTodoCommand(BaseCommand):
    title = String(required=True, max_length=256)


@domain.command(part_of="TodoItem")
class MarkTodoDoneCommand(BaseCommand):
    todo_id = String(required=True)


# -------------------------------------------------------------------
# Events
# -------------------------------------------------------------------

@domain.event(part_of="TodoItem")
class TodoCreatedEvent(BaseEvent):
    todo_id = String(required=True)
    title = String(required=True)


@domain.event(part_of="TodoItem")
class TodoMarkedDoneEvent(BaseEvent):
    todo_id = String(required=True)


# -------------------------------------------------------------------
# Aggregate
# -------------------------------------------------------------------

@domain.aggregate
class TodoItem:
    id = Auto(identifier=True)
    title = String(required=True, max_length=256)
    created_at = DateTime(default=datetime.now())
    is_done = Boolean(default=False)

    def create(self):
        event = TodoCreatedEvent(todo_id=self.id, title=self.title)
        return event

    def mark_done(self):
        event = TodoMarkedDoneEvent(todo_id=self.id)
        self.is_done = True
        return event


# -------------------------------------------------------------------
# Command Handler
# -------------------------------------------------------------------

@domain.command_handler(part_of="TodoItem")
class TodoCommandHandler(BaseCommandHandler):

    @handle(CreateTodoCommand)
    def handle_create_todo_command(self, command: CreateTodoCommand):
        print("=> CreateTodo command received")

        todo = TodoItem(title=command.title)
        todo.create()

        repo = current_domain.repository_for(TodoItem)
        repo.add(todo)

        print("=> TodoItem aggregate created and persisted with id:", todo.id)
        return todo

    @handle(MarkTodoDoneCommand)
    def handle_mark_todo_done_command(self, command: MarkTodoDoneCommand):
        repo = current_domain.repository_for(TodoItem)
        todo = repo.get(command.todo_id)
        todo.mark_done()
        repo.add(todo)
        return todo


# -------------------------------------------------------------------
# Projection (Read Model)
# -------------------------------------------------------------------

@domain.projection(provider="default")
class TodoProjection(BaseProjection):
    id = String(identifier=True)
    title = String()
    is_done = Boolean(default=False)


# -------------------------------------------------------------------
# Projector (Event → Projection)
# -------------------------------------------------------------------

@domain.projector(projector_for=TodoProjection, aggregates=[TodoItem])
class TodoProjector:

    @on(TodoCreatedEvent)
    def on_todo_created(self, event: TodoCreatedEvent):
        print("=>  TodoCreatedEvent received in TodoProjector")
        return TodoProjection(
            id=event.todo_id,
            title=event.title,
            is_done=False
        )

    @on(TodoMarkedDoneEvent)
    def project_mark_done(self, event: TodoMarkedDoneEvent):
        print("=>  TodoMarkedDoneEvent received in TodoProjector")
        projection = self.repo.get(event.id)
        projection.is_done = True
        return projection


# -------------------------------------------------------------------
# Main Program
# -------------------------------------------------------------------

def main():
    print("\n=== CQRS Demo (Protean TodoApp) ===\n")

    domain.init()
    print("=> Domain initialized")

    with domain.domain_context():
        provider = domain.providers.get("default")
        creator = getattr(provider, "_create_database_artifacts", None)

        if callable(creator):
            creator()
            print("=> Database tables created")

        # Write Operation
        cmd = CreateTodoCommand(title="Learn Protean CQRS")
        domain.process(cmd, asynchronous=False)
        print("=> CreateTodo command processed")

        # Read Operation
        projection_repo = domain.repository_for(TodoProjection)
        todos = projection_repo._dao.query.all()

        print("=> Read Model contains:")
        for t in todos:
            print(f"   - {t.id}: {t.title} (done? {t.is_done})")

        # Mark Done
        first_id = todos.first.id
        domain.process(MarkTodoDoneCommand(id=first_id), asynchronous=False)
        print("=> MarkTodoDone command processed")

        # Read Again
        updated = projection_repo.get(first_id)
        print(f"=> Updated Read Model: {updated.title}, done: {updated.is_done}")


if __name__ == "__main__":
    main()
