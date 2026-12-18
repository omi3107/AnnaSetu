"""Rules that hold for every stack: region, one role per Lambda, least privilege."""

from annasetu_infra.settings import REGION


def test_every_stack_is_in_mumbai(stacks):
    for stack in stacks.values():
        assert stack.region == REGION


def test_each_lambda_has_its_own_role(templates):
    roles = []
    for t in templates.values():
        for fn in t.find_resources("AWS::Lambda::Function").values():
            roles.append(str(fn["Properties"]["Role"]))
    assert roles, "expected at least one Lambda"
    assert len(roles) == len(set(roles))


def test_lambdas_run_python_312_on_arm_with_tracing(templates):
    for t in templates.values():
        for fn in t.find_resources("AWS::Lambda::Function").values():
            p = fn["Properties"]
            assert p["Runtime"] == "python3.12"
            assert p["Architectures"] == ["arm64"]
            assert p["TracingConfig"] == {"Mode": "Active"}


def test_health_role_has_only_tracing_permissions(templates):
    t = templates["api"]
    (health,) = [
        fn
        for fn in t.find_resources("AWS::Lambda::Function").values()
        if fn["Properties"]["Handler"] == "annasetu.handlers.rest.health.handler"
    ]
    role_id = health["Properties"]["Role"]["Fn::GetAtt"][0]
    actions = set()
    for policy in t.find_resources("AWS::IAM::Policy").values():
        if {"Ref": role_id} in policy["Properties"]["Roles"]:
            for st in policy["Properties"]["PolicyDocument"]["Statement"]:
                a = st["Action"]
                actions.update(a if isinstance(a, list) else [a])
    assert actions <= {"xray:PutTraceSegments", "xray:PutTelemetryRecords"}
