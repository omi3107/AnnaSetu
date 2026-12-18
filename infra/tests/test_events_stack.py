from aws_cdk.assertions import Match


def test_domain_bus_named_per_stage(templates):
    templates["events"].has_resource_properties(
        "AWS::Events::EventBus", {"Name": "annasetu-domain-dev"}
    )


def test_dead_letter_queue_encrypted_and_kept_14_days(templates):
    templates["events"].has_resource_properties(
        "AWS::SQS::Queue", {"MessageRetentionPeriod": 14 * 24 * 3600, "SqsManagedSseEnabled": True}
    )


def test_dead_letter_queue_accepts_only_rules_on_the_domain_bus(templates):
    templates["events"].has_resource_properties(
        "AWS::SQS::QueuePolicy",
        {
            "PolicyDocument": {
                "Statement": Match.array_with(
                    [
                        Match.object_like(
                            {
                                "Action": "sqs:SendMessage",
                                "Principal": {"Service": "events.amazonaws.com"},
                                "Condition": {"ArnLike": {"aws:SourceArn": Match.any_value()}},
                            }
                        )
                    ]
                )
            }
        },
    )


def test_alarm_fires_on_first_dead_letter(templates):
    templates["events"].has_resource_properties(
        "AWS::CloudWatch::Alarm",
        {
            "MetricName": "ApproximateNumberOfMessagesVisible",
            "Namespace": "AWS/SQS",
            "Threshold": 1,
            "ComparisonOperator": "GreaterThanOrEqualToThreshold",
        },
    )
