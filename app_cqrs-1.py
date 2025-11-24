from datetime import datetime

from protean import Domain, handle
from protean.fields import String, DateTime, Boolean, Auto
from protean.core.command import BaseCommand
from protean.core.command_handler import BaseCommandHandler
from protean.core.projection import BaseProjection
from protean.utils.globals import current_domain

# -----------------------------------------------------------------------------
# Domain setup
# -----------------------------------------------------------------------------
domain = Domain(
    name="TodoApp",
    config={
        "databases": {
            "default": {"provider": "sqlite", "database_uri": "sqlite:///todo-cqrs.db"}
        }
    },
)

# -----------------------------------------------------------------------------
# Commands
# -----------------------------------------------------------------------------
@domain.command(part_of="TodoItem")
class CreateTodoCommand(BaseCommand):
    title = String(required=True, max_length=256)


@domain.command(part_of="TodoItem")
class MarkTodoDoneCommand(BaseCommand):
    todo_id = String(required=True)


# -----------------------------------------------------------------------------
# Aggregate (Write Model)
# -----------------------------------------------------------------------------
@domain.aggregate
class TodoItem:
    id = Auto(identifier=True)
    title = String(required=True, max_length=256)
    created_at = DateTime(default=datetime.now)
    is_done = Boolean(default=False)

    def mark_done(self):
        if not self.is_done:
            self.is_done = True


# -----------------------------------------------------------------------------
# Projection (Read Model)
# -----------------------------------------------------------------------------
@domain.projection(provider="default")
class TodoProjection(BaseProjection):
    id = String(identifier=True)
    title = String()
    is_done = Boolean(default=False)


# -----------------------------------------------------------------------------
# Command Handler
#   In this simple example we:
#     - write to the aggregate table (todo_item)
#     - also update the projection table (todo_projection)
# -----------------------------------------------------------------------------
@domain.command_handler(part_of="TodoItem")
class TodoCommandHandler(BaseCommandHandler):

    @handle(CreateTodoCommand)
    def handle_create_todo(self, command: CreateTodoCommand):
        print("=> CreateTodoCommand received")

        # Write model
        todo = TodoItem(title=command.title)
        aggregate_repo = current_domain.repository_for(TodoItem)
        aggregate_repo.add(todo)
        print("=> TodoItem aggregate created with id:", todo.id)

        # Read model (projection)
        projection_repo = current_domain.repository_for(TodoProjection)
        projection = TodoProjection(
            id=str(todo.id),
            title=todo.title,
            is_done=False,
        )
        projection_repo.add(projection)
        print("=> TodoProjection created with id:", projection.id)

        return todo

    @handle(MarkTodoDoneCommand)
    def handle_mark_todo_done(self, command: MarkTodoDoneCommand):
        print("=> MarkTodoDoneCommand received for id:", command.todo_id)

        aggregate_repo = current_domain.repository_for(TodoItem)
        projection_repo = current_domain.repository_for(TodoProjection)

        # Update write model
        todo = aggregate_repo.get(command.todo_id)
        todo.mark_done()
        aggregate_repo.add(todo)
        print("=> TodoItem marked done in aggregate table")

        # Update read model
        projection = projection_repo.get(command.todo_id)
        projection.is_done = True
        projection_repo.add(projection)
        print("=> TodoProjection marked done in projection table")

        return todo


# -----------------------------------------------------------------------------
# Demo / Main
# -----------------------------------------------------------------------------
def main():
    print("\n=== CQRS Demo (Protean TodoApp) ===\n")

    # Initialize domain and create DB artifacts
    domain.init()
    print("=> Domain initialized")

    with domain.domain_context():
        provider = domain.providers.get("default")
        creator = getattr(provider, "_create_database_artifacts", None)
        if callable(creator):
            creator()
            print("=> Database tables created")

        # --------------------------------------------------
        # Create Todo
        # --------------------------------------------------
        create_cmd = CreateTodoCommand(title="Learn Protean CQRS")
        domain.process(create_cmd, asynchronous=False)
        print("=> CreateTodoCommand processed")

        # --------------------------------------------------
        # Read from projection table
        # --------------------------------------------------
        projection_repo = domain.repository_for(TodoProjection)

        # Using the underlying DAO to show all rows in todo_projection
        todos = projection_repo._dao.query.all()
        print("\n=> Read Model (todo_projection) contains:")
        for t in todos:
            print(f"   - {t.id}: {t.title} (done? {t.is_done})")

        if not todos:
            print("   (no rows found in todo_projection)")
            return

        # Get the first projection row
        first = todos.first
        first_id = first.id

        # --------------------------------------------------
        # Mark as done
        # --------------------------------------------------
        mark_cmd = MarkTodoDoneCommand(todo_id=first_id)
        domain.process(mark_cmd, asynchronous=False)
        print("\n=> MarkTodoDoneCommand processed")

        # --------------------------------------------------
        # Read again from projection
        # --------------------------------------------------
        updated = projection_repo.get(first_id)
        print(f"\n=> Updated Read Model: {updated.id}: {updated.title}, done: {updated.is_done}")


if __name__ == "__main__":
    main()
