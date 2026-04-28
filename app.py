import os
import functools
import yaml
import boto3
from flask import Flask, render_template, request, Response, redirect, url_for
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

AUTH_USERNAME = os.environ["AUTH_USERNAME"]
AUTH_PASSWORD = os.environ["AUTH_PASSWORD"]
AWS_REGION = os.environ["AWS_REGION"]


def load_servers():
    with open("servers.yml") as f:
        return yaml.safe_load(f)["servers"]


def get_ec2():
    return boto3.client(
        "ec2",
        region_name=AWS_REGION,
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
    )


def get_statuses(server_ids):
    ec2 = get_ec2()
    resp = ec2.describe_instances(InstanceIds=server_ids)
    statuses = {}
    for reservation in resp["Reservations"]:
        for instance in reservation["Instances"]:
            statuses[instance["InstanceId"]] = instance["State"]["Name"]
    return statuses


def requires_auth(f):
    @functools.wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or auth.username != AUTH_USERNAME or auth.password != AUTH_PASSWORD:
            return Response(
                "Unauthorized", 401,
                {"WWW-Authenticate": 'Basic realm="Panel"'}
            )
        return f(*args, **kwargs)
    return decorated


@app.route("/")
@requires_auth
def index():
    servers = load_servers()
    ids = [s["id"] for s in servers]
    statuses = get_statuses(ids)
    for s in servers:
        s["status"] = statuses.get(s["id"], "unknown")
    return render_template("index.html", servers=servers)


@app.route("/action", methods=["POST"])
@requires_auth
def action():
    instance_id = request.form["instance_id"]
    act = request.form["action"]
    ec2 = get_ec2()
    if act == "start":
        ec2.start_instances(InstanceIds=[instance_id])
    elif act == "stop":
        ec2.stop_instances(InstanceIds=[instance_id])
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
