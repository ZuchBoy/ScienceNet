import pytest
from pymongo.errors import PyMongoError

from models.database import DatabaseManager


class FakeCollection:
    def __init__(self, name: str, fail_index: bool = False):
        self.name = name
        self.fail_index = fail_index
        self.indexes: list[tuple[str | list[tuple[str, int]], bool]] = []

    async def create_index(
        self,
        field: str | list[tuple[str, int]],
        unique: bool = False,
    ) -> str:
        if self.fail_index:
            raise PyMongoError("index creation failed")
        if (field, unique) not in self.indexes:
            self.indexes.append((field, unique))
        keys = [(field, 1)] if isinstance(field, str) else field
        return "_".join(f"{key}_{direction}" for key, direction in keys)

    async def index_information(self) -> dict[str, dict]:
        information = {}
        for field, unique in self.indexes:
            keys = [(field, 1)] if isinstance(field, str) else field
            name = "_".join(f"{key}_{direction}" for key, direction in keys)
            information[name] = {"key": keys, "unique": unique}
        return information

    async def drop_index(self, name: str) -> None:
        self.indexes = [
            (field, unique)
            for field, unique in self.indexes
            if self._index_name(field) != name
        ]

    @staticmethod
    def _index_name(field: str | list[tuple[str, int]]) -> str:
        keys = [(field, 1)] if isinstance(field, str) else field
        return "_".join(f"{key}_{direction}" for key, direction in keys)


class FakeAdmin:
    def __init__(self, should_fail: bool = False):
        self.should_fail = should_fail
        self.commands: list[str] = []

    async def command(self, cmd: str) -> dict:
        self.commands.append(cmd)
        if self.should_fail:
            raise PyMongoError("ping failed")
        return {"ok": 1}


class FakeDatabase:
    def __init__(self, name: str, fail_index: bool = False):
        self.name = name
        self.fail_index = fail_index
        self.collections: dict[str, FakeCollection] = {}

    def __getitem__(self, item: str) -> FakeCollection:
        if item not in self.collections:
            self.collections[item] = FakeCollection(item, fail_index=self.fail_index)
        return self.collections[item]


class FakeMongoClient:
    def __init__(
        self,
        uri: str,
        fail_ping: bool = False,
        fail_index: bool = False,
        fail_close: bool = False,
    ):
        self.uri = uri
        self.databases: dict[str, FakeDatabase] = {}
        self.admin = FakeAdmin(should_fail=fail_ping)
        self.fail_index = fail_index
        self.fail_close = fail_close
        self.closed = False

    def __getitem__(self, name: str) -> FakeDatabase:
        if name not in self.databases:
            self.databases[name] = FakeDatabase(name, fail_index=self.fail_index)
        return self.databases[name]

    async def close(self) -> None:
        if self.fail_close:
            raise PyMongoError("client close failed")
        self.closed = True


@pytest.fixture(autouse=True)
def reset_database_manager():
    manager = DatabaseManager()
    manager._client = None
    manager._db = None
    yield manager
    manager._client = None
    manager._db = None


def test_database_manager_is_singleton():
    assert DatabaseManager() is DatabaseManager()


def test_get_database_raises_when_disconnected(reset_database_manager):
    with pytest.raises(RuntimeError, match="Database is not connected."):
        reset_database_manager.get_database()


@pytest.mark.anyio
async def test_connect_creates_indexes_and_returns_collections(reset_database_manager):
    created_clients: list[FakeMongoClient] = []

    def factory(uri: str) -> FakeMongoClient:
        client = FakeMongoClient(uri)
        created_clients.append(client)
        return client

    await reset_database_manager.connect(
        uri="mongodb://localhost:27017",
        db_name="sciencenet_test",
        client_factory=factory,
    )

    assert len(created_clients) == 1
    assert created_clients[0].uri == "mongodb://localhost:27017"

    media_col = reset_database_manager.get_collection("nasa_media")
    cache_col = reset_database_manager.get_collection("nasa_search_cache")
    assert media_col.indexes == [("nasa_id", True)]
    assert cache_col.indexes == [([("query", 1), ("page", 1), ("page_size", 1)], True)]

    # Calling connect again while connected should be a no-op
    await reset_database_manager.connect(client_factory=factory)
    assert len(created_clients) == 1

    assert await reset_database_manager.ping() is True
    assert created_clients[0].admin.commands == ["ping"]

    await reset_database_manager.close()
    assert created_clients[0].closed is True
    assert await reset_database_manager.ping() is False


@pytest.mark.anyio
async def test_ensure_indexes_replaces_legacy_query_only_cache_index(
    reset_database_manager,
):
    mongo_client = FakeMongoClient("mongodb://localhost:27017")
    reset_database_manager._client = mongo_client
    reset_database_manager._db = mongo_client["sciencenet_test"]
    cache_collection = reset_database_manager.get_collection("nasa_search_cache")
    cache_collection.indexes.append(("query", True))

    await reset_database_manager.ensure_indexes()

    assert ("query", True) not in cache_collection.indexes
    assert (
        [("query", 1), ("page", 1), ("page_size", 1)],
        True,
    ) in cache_collection.indexes


@pytest.mark.anyio
async def test_ping_returns_false_on_pymongo_error(reset_database_manager):
    await reset_database_manager.connect(
        uri="mongodb://localhost:27017",
        db_name="sciencenet_test",
        client_factory=lambda uri: FakeMongoClient(uri, fail_ping=True),
    )

    assert await reset_database_manager.ping() is False


@pytest.mark.anyio
async def test_connect_closes_and_resets_when_index_creation_fails(
    reset_database_manager,
):
    created_clients: list[FakeMongoClient] = []

    def failing_factory(uri: str) -> FakeMongoClient:
        client = FakeMongoClient(uri, fail_index=True)
        created_clients.append(client)
        return client

    with pytest.raises(PyMongoError, match="index creation failed"):
        await reset_database_manager.connect(
            uri="mongodb://localhost:27017",
            db_name="sciencenet_test",
            client_factory=failing_factory,
        )

    assert len(created_clients) == 1
    assert created_clients[0].closed is True
    assert reset_database_manager._client is None
    assert reset_database_manager._db is None
    with pytest.raises(RuntimeError, match="Database is not connected."):
        reset_database_manager.get_database()


@pytest.mark.anyio
async def test_connect_passes_configurable_server_selection_timeout(
    reset_database_manager, monkeypatch
):
    captured_kwargs: list[dict] = []

    def fake_async_client(uri: str, **kwargs) -> FakeMongoClient:
        captured_kwargs.append({"uri": uri, **kwargs})
        return FakeMongoClient(uri)

    monkeypatch.setattr("models.database.AsyncMongoClient", fake_async_client)
    monkeypatch.setenv("MONGODB_SERVER_SELECTION_TIMEOUT_MS", "2500")

    await reset_database_manager.connect()

    assert len(captured_kwargs) == 1
    assert captured_kwargs[0]["serverSelectionTimeoutMS"] == 2500


@pytest.mark.anyio
async def test_close_clears_handles_when_client_close_fails(reset_database_manager):
    client = FakeMongoClient("mongodb://localhost:27017", fail_close=True)
    reset_database_manager._client = client
    reset_database_manager._db = FakeDatabase("sciencenet_test")

    with pytest.raises(PyMongoError, match="client close failed"):
        await reset_database_manager.close()

    assert reset_database_manager._client is None
    assert reset_database_manager._db is None
    with pytest.raises(RuntimeError, match="Database is not connected."):
        reset_database_manager.get_database()
