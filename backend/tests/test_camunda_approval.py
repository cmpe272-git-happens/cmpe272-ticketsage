from app.workflows import camunda


def test_service_request_approval_completes_camunda_manager_task(monkeypatch):
    calls = []

    def fake_request(method, path, payload=None):
        calls.append((method, path, payload))
        if method == "GET":
            return [{"id": "manager-task"}]
        return {"id": "process-42"}

    monkeypatch.setattr(camunda, "_request", fake_request)

    instance_id = camunda.start_approval(42, "REQ-1042")
    camunda.complete_approval(instance_id, True, "Approved by the IT manager")

    assert instance_id == "process-42"
    assert calls[0][0] == "POST"
    assert calls[1][0] == "GET"
    assert calls[2][0] == "POST"
    assert calls[2][2]["variables"]["approved"]["value"] is True


def test_rejection_is_sent_as_a_false_approval_variable(monkeypatch):
    calls = []

    def fake_request(method, path, payload=None):
        calls.append((method, path, payload))
        return [{"id": "task"}] if method == "GET" else {}

    monkeypatch.setattr(
        camunda,
        "_request",
        fake_request,
    )

    camunda.complete_approval("process-1", False, "Manager rejected the request")

    assert calls[-1][2]["variables"]["approved"]["value"] is False
