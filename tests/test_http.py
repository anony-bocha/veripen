from veripen.core.http import HttpProbe
from veripen.core.schemas import ExploitClaim, InjectionPoint, VulnerabilityType


def _claim(**kwargs):
    base = dict(
        target_url="http://127.0.0.1:9999/base",
        vulnerability_type=VulnerabilityType.COMMAND_INJECTION,
        injection_point=InjectionPoint.QUERY_PARAM,
        parameter_name="cmd",
        candidate_payload="; echo {CMD}",
    )
    base.update(kwargs)
    return ExploitClaim(**base)


def test_query_param_request():
    request = HttpProbe().build_request(_claim(), "; echo $((1+2))")
    assert request["params"] == {"cmd": "; echo $((1+2))"}
    assert request["content"] is None


def test_post_body_parameter_request():
    request = HttpProbe().build_request(
        _claim(injection_point=InjectionPoint.POST_BODY), "value"
    )
    assert request["content"] == "cmd=value"
    assert request["headers"]["Content-Type"] == "application/x-www-form-urlencoded"


def test_raw_body_request():
    request = HttpProbe().build_request(
        _claim(injection_point=InjectionPoint.RAW_BODY, parameter_name=None), "raw-body"
    )
    assert request["content"] == "raw-body"


def test_header_request():
    request = HttpProbe().build_request(
        _claim(
            injection_point=InjectionPoint.HTTP_HEADER,
            parameter_name="Content-Type",
            http_method="GET",
        ),
        "%{1+2}",
    )
    assert request["headers"]["Content-Type"] == "%{1+2}"


def test_json_request():
    request = HttpProbe().build_request(
        _claim(injection_point=InjectionPoint.JSON_FIELD, parameter_name="script"),
        "(1+2)",
    )
    assert request["json"] == {"script": "(1+2)"}
    assert request["headers"]["Content-Type"] == "application/json"


def test_url_path_request_preserves_encoded_payload():
    request = HttpProbe().build_request(
        _claim(injection_point=InjectionPoint.URL_PATH, parameter_name=None),
        "/struts2-showcase/%24%7B1%2B2%7D/action.action",
    )
    assert request["url"].endswith("/struts2-showcase/%24%7B1%2B2%7D/action.action")
