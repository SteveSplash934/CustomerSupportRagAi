import uuid
from locust import HttpUser, task, between


class SupportRagLoadTestUser(HttpUser):
    wait_time = between(1, 3)

    @task(3)
    def check_health(self):
        self.client.get("/api/v1/health")

    @task(2)
    def list_files(self):
        self.client.get("/api/v1/files/list?limit=10&offset=0")

    @task(1)
    def get_chat_history(self):
        session_id = f"load_test_session_{uuid.uuid4()}"
        self.client.get(f"/api/v1/chat/history?session_id={session_id}")