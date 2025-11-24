from protean import Domain
from protean.fields import Auto, String, Boolean, DateTime
from datetime import datetime

domain = Domain(
    name="TodoApp",
    config= {
        "databases": {
            "default": {"provider": "sqlite", "database_uri": "sqlite:///todo-ddd.db"}
        }
    }
)

@domain.aggregate
class TodoItem:
    id = Auto(identifier=True)
    title = String(required=True, max_length=256)
    created_at = DateTime(default=datetime.now())
    is_done = Boolean(default=False)


def main():
    print("=" * 60)
    print("LIFECYCLE WALKTHROUGH: Protean Aggregate")
    print("=" * 60)
    # Short-circuit main to run a lifecycle.
    print("\n[LIFECYCLE] Running aggregate-only walkthrough ...")

    # Initialize domain and providers immediately (we won't run the original steps below).
    domain.init()
    print("  ✓ Domain initialized (TodoApp)")

    with domain.domain_context():
        # Create only the schema/artifact if provider supports it.
        provider = domain.providers.get("default")
        if provider:
            create_tables = getattr(provider, "_create_database_artifacts", None)
            if callable(create_tables):
                create_tables()
                print("  ✓ Database artifacts created for TodoItem")

        # Instantiate a TodoItem aggregate.

        todo = TodoItem(title="Need to learn protean")
        print(f"  ✓ TodoItem instance created (id: {todo.id})")
        repo = domain.repository_for(TodoItem)
        repo.add(todo)
        todo_id = todo.id
        print(f"  ✓ TodoItem persisted (id: {todo_id})")
        loaded_todo = repo.get(todo_id)
        print(f"  ✓ TodoItem retrieved (id: {loaded_todo.id})")
        print(f"  ✓ Title: {loaded_todo.title}")

if __name__ == '__main__':
    main()