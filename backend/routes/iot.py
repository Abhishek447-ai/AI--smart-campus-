from flask import Blueprint, request, jsonify, g
from database.db import get_db
from utils.helpers import token_required, roles_allowed
from importlib import import_module
from datetime import datetime, timezone
import random

iot_bp = Blueprint('iot', __name__)
ObjectId = import_module("bson").ObjectId


def _now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


DEFAULT_IOT_DEVICES = [
    {
        "name": "Smart Classroom A-101",
        "device_code": "IOT-CLS-101",
        "category": "Classroom",
        "location": "Academic Block A - Floor 1",
        "protocol": "MQTT",
        "status": "online",
        "temperature": 23.4,
        "humidity": 48,
        "occupancy": 42,
        "capacity": 60,
        "aqi": 38,
        "lights_on": True,
        "ac_on": True,
        "power_kw": 2.4,
        "last_updated": _now_iso(),
    },
    {
        "name": "CS Innovation Lab 204",
        "device_code": "IOT-LAB-204",
        "category": "Classroom",
        "location": "Tech Block - Floor 2",
        "protocol": "MQTT",
        "status": "online",
        "temperature": 21.8,
        "humidity": 44,
        "occupancy": 28,
        "capacity": 40,
        "aqi": 41,
        "lights_on": True,
        "ac_on": True,
        "power_kw": 4.8,
        "last_updated": _now_iso(),
    },
    {
        "name": "Central Smart Library",
        "device_code": "IOT-LIB-001",
        "category": "Environment",
        "location": "Knowledge Center",
        "protocol": "Wi-Fi",
        "status": "online",
        "temperature": 22.5,
        "humidity": 46,
        "occupancy": 115,
        "capacity": 200,
        "aqi": 32,
        "lights_on": True,
        "ac_on": True,
        "power_kw": 5.6,
        "last_updated": _now_iso(),
    },
    {
        "name": "Main Auditorium HVAC",
        "device_code": "IOT-AUD-001",
        "category": "Classroom",
        "location": "Convention Wing",
        "protocol": "BACnet/IP",
        "status": "online",
        "temperature": 24.0,
        "humidity": 50,
        "occupancy": 0,
        "capacity": 350,
        "aqi": 29,
        "lights_on": False,
        "ac_on": False,
        "power_kw": 0.3,
        "last_updated": _now_iso(),
    },
    {
        "name": "Rooftop Solar Microgrid",
        "device_code": "IOT-ENG-SOL1",
        "category": "Energy",
        "location": "Main Building Roof",
        "protocol": "Modbus TCP",
        "status": "online",
        "temperature": 31.2,
        "humidity": 39,
        "occupancy": 0,
        "capacity": 0,
        "aqi": 45,
        "lights_on": True,
        "ac_on": False,
        "power_kw": 18.5,
        "solar_generation_kw": 24.2,
        "battery_pct": 86,
        "last_updated": _now_iso(),
    },
    {
        "name": "Smart Parking Gate & Slots",
        "device_code": "IOT-PRK-001",
        "category": "Utility",
        "location": "North Campus Gate",
        "protocol": "LoRaWAN",
        "status": "online",
        "temperature": 27.6,
        "humidity": 52,
        "occupancy": 64,
        "capacity": 100,
        "aqi": 68,
        "lights_on": True,
        "ac_on": False,
        "power_kw": 0.9,
        "last_updated": _now_iso(),
    },
    {
        "name": "Hostel B Water & Pump Node",
        "device_code": "IOT-WTR-002",
        "category": "Utility",
        "location": "Hostel Block B",
        "protocol": "LoRaWAN",
        "status": "online",
        "temperature": 25.1,
        "humidity": 61,
        "occupancy": 0,
        "capacity": 100,
        "water_level_pct": 78,
        "aqi": 35,
        "lights_on": True,
        "ac_on": False,
        "power_kw": 1.6,
        "last_updated": _now_iso(),
    },
    {
        "name": "Cafeteria Smart Waste Bin",
        "device_code": "IOT-BIN-003",
        "category": "Environment",
        "location": "Student Food Court",
        "protocol": "LoRaWAN",
        "status": "warning",
        "temperature": 28.4,
        "humidity": 58,
        "occupancy": 88,
        "capacity": 100,
        "fill_level_pct": 88,
        "aqi": 74,
        "lights_on": False,
        "ac_on": False,
        "power_kw": 0.1,
        "last_updated": _now_iso(),
    },
]


def _ensure_seeded(db):
    if db.iot_devices.count_documents({}) == 0:
        docs = [dict(d) for d in DEFAULT_IOT_DEVICES]
        db.iot_devices.insert_many(docs)
        db.iot_logs.insert_one({
            "device_code": "SYSTEM",
            "device_name": "IoT Gateway",
            "event": "Initialized 8 virtual Smart Campus IoT sensor nodes",
            "level": "info",
            "timestamp": _now_iso(),
        })


def _serialize_device(doc):
    doc["_id"] = str(doc["_id"])
    return doc


def _compute_summary(devices):
    total = len(devices)
    online = sum(1 for d in devices if d.get("status") in ("online", "warning"))
    alerts = sum(1 for d in devices if d.get("status") == "warning" or d.get("temperature", 0) > 29.5 or d.get("fill_level_pct", 0) >= 85)
    temps = [d["temperature"] for d in devices if isinstance(d.get("temperature"), (int, float))]
    avg_temp = round(sum(temps) / len(temps), 1) if temps else 0.0
    total_power = round(sum(d.get("power_kw", 0) for d in devices if d.get("category") != "Energy"), 2)
    total_occupancy = sum(d.get("occupancy", 0) for d in devices if d.get("category") in ("Classroom", "Environment") and d.get("capacity", 0) > 0)
    return {
        "total_devices": total,
        "online_devices": online,
        "alerts_count": alerts,
        "avg_temperature": avg_temp,
        "total_power_kw": total_power,
        "total_occupancy": total_occupancy,
    }


@iot_bp.route('/devices', methods=['GET'])
@token_required
def get_iot_devices():
    try:
        db = get_db()
        _ensure_seeded(db)
        devices = [_serialize_device(d) for d in db.iot_devices.find().sort("device_code", 1)]
        logs = list(db.iot_logs.find().sort("_id", -1).limit(15))
        for l in logs:
            l["_id"] = str(l["_id"])
        return jsonify({
            "devices": devices,
            "summary": _compute_summary(devices),
            "logs": logs,
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@iot_bp.route('/simulate', methods=['POST'])
@token_required
def simulate_telemetry():
    try:
        db = get_db()
        _ensure_seeded(db)
        devices = list(db.iot_devices.find())
        now = _now_iso()
        events_created = []

        for d in devices:
            if d.get("status") == "offline":
                continue

            new_temp = round(max(18.0, min(35.0, d.get("temperature", 24.0) + random.uniform(-0.6, 0.6))), 1)
            new_hum = int(max(30, min(80, d.get("humidity", 50) + random.randint(-2, 2))))
            new_aqi = int(max(20, min(150, d.get("aqi", 40) + random.randint(-4, 4))))

            updates = {
                "temperature": new_temp,
                "humidity": new_hum,
                "aqi": new_aqi,
                "last_updated": now,
            }

            cap = d.get("capacity", 0)
            if cap > 0 and d.get("category") in ("Classroom", "Environment", "Utility"):
                if "fill_level_pct" in d:
                    new_fill = int(max(10, min(100, d.get("fill_level_pct", 50) + random.randint(-1, 3))))
                    updates["fill_level_pct"] = new_fill
                    updates["occupancy"] = new_fill
                    updates["status"] = "warning" if new_fill >= 85 else "online"
                elif "water_level_pct" in d:
                    new_lvl = int(max(20, min(100, d.get("water_level_pct", 70) + random.randint(-2, 2))))
                    updates["water_level_pct"] = new_lvl
                    updates["status"] = "warning" if new_lvl <= 25 else "online"
                else:
                    delta = random.randint(-3, 3)
                    new_occ = int(max(0, min(cap, d.get("occupancy", 0) + delta)))
                    updates["occupancy"] = new_occ

            if "solar_generation_kw" in d:
                updates["solar_generation_kw"] = round(max(5.0, min(32.0, d.get("solar_generation_kw", 20.0) + random.uniform(-1.5, 1.5))), 1)
                updates["battery_pct"] = int(max(20, min(100, d.get("battery_pct", 80) + random.randint(-1, 2))))

            # Slight power fluctuation
            base_pwr = d.get("power_kw", 1.0)
            if d.get("lights_on") or d.get("ac_on"):
                updates["power_kw"] = round(max(0.2, base_pwr + random.uniform(-0.15, 0.15)), 2)

            if new_temp > 29.5 and d.get("category") != "Energy":
                updates["status"] = "warning"
                events_created.append({
                    "device_code": d["device_code"],
                    "device_name": d["name"],
                    "event": f"High temperature alert ({new_temp}°C)",
                    "level": "warning",
                    "timestamp": now,
                })

            db.iot_devices.update_one({"_id": d["_id"]}, {"$set": updates})

        if not events_created:
            events_created.append({
                "device_code": "SIM-TICK",
                "device_name": "Telemetry Simulator",
                "event": f"Simulated live sensor telemetry tick across {len(devices)} nodes",
                "level": "info",
                "timestamp": now,
            })

        db.iot_logs.insert_many(events_created)

        updated_devices = [_serialize_device(d) for d in db.iot_devices.find().sort("device_code", 1)]
        logs = list(db.iot_logs.find().sort("_id", -1).limit(15))
        for l in logs:
            l["_id"] = str(l["_id"])

        return jsonify({
            "message": "Telemetry simulated",
            "devices": updated_devices,
            "summary": _compute_summary(updated_devices),
            "logs": logs,
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@iot_bp.route('/devices/<device_id>/toggle', methods=['PUT'])
@token_required
@roles_allowed('admin', 'faculty')
def toggle_device_control(device_id):
    try:
        db = get_db()
        data = request.get_json() or {}
        control = data.get("control")  # "lights_on", "ac_on", "status"

        device = db.iot_devices.find_one({"_id": ObjectId(device_id)})
        if not device:
            return jsonify({"error": "IoT device not found"}), 404

        now = _now_iso()
        updates = {"last_updated": now}
        event_msg = ""

        if control == "lights_on":
            new_val = not device.get("lights_on", False)
            updates["lights_on"] = new_val
            pwr = device.get("power_kw", 1.0) + (0.6 if new_val else -0.6)
            updates["power_kw"] = round(max(0.1, pwr), 2)
            event_msg = f"Smart Lights turned {'ON' if new_val else 'OFF'}"
        elif control == "ac_on":
            new_val = not device.get("ac_on", False)
            updates["ac_on"] = new_val
            pwr = device.get("power_kw", 1.0) + (1.8 if new_val else -1.8)
            updates["power_kw"] = round(max(0.1, pwr), 2)
            event_msg = f"HVAC / AC turned {'ON' if new_val else 'OFF'}"
        elif control == "status":
            new_status = "offline" if device.get("status") != "offline" else "online"
            updates["status"] = new_status
            if new_status == "offline":
                updates["lights_on"] = False
                updates["ac_on"] = False
                updates["power_kw"] = 0.0
            else:
                updates["power_kw"] = 1.2
            event_msg = f"Node switched {new_status.upper()}"
        else:
            return jsonify({"error": "Invalid control field"}), 400

        db.iot_devices.update_one({"_id": ObjectId(device_id)}, {"$set": updates})
        db.iot_logs.insert_one({
            "device_code": device["device_code"],
            "device_name": device["name"],
            "event": f"{event_msg} by {getattr(g, 'email', 'User')}",
            "level": "info",
            "timestamp": now,
        })

        updated = _serialize_device(db.iot_devices.find_one({"_id": ObjectId(device_id)}))
        return jsonify({"message": event_msg, "device": updated}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@iot_bp.route('/devices', methods=['POST'])
@token_required
@roles_allowed('admin')
def create_iot_device():
    try:
        db = get_db()
        data = request.get_json() or {}
        name = (data.get("name") or "").strip()
        location = (data.get("location") or "").strip()
        category = (data.get("category") or "Classroom").strip()
        protocol = (data.get("protocol") or "MQTT").strip()

        if not name or not location:
            return jsonify({"error": "Device name and location are required"}), 400

        code = f"IOT-{category[:3].upper()}-{random.randint(100, 999)}"
        now = _now_iso()
        doc = {
            "name": name,
            "device_code": code,
            "category": category,
            "location": location,
            "protocol": protocol,
            "status": "online",
            "temperature": round(random.uniform(21.0, 26.0), 1),
            "humidity": random.randint(40, 58),
            "occupancy": random.randint(0, 30) if category == "Classroom" else 0,
            "capacity": 50 if category == "Classroom" else 100,
            "aqi": random.randint(28, 55),
            "lights_on": True,
            "ac_on": False,
            "power_kw": round(random.uniform(0.8, 2.2), 2),
            "last_updated": now,
        }
        res = db.iot_devices.insert_one(doc)
        doc["_id"] = str(res.inserted_id)

        db.iot_logs.insert_one({
            "device_code": code,
            "device_name": name,
            "event": f"Virtual IoT node registered ({protocol})",
            "level": "info",
            "timestamp": now,
        })

        return jsonify({"message": "Virtual IoT device added", "device": doc}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@iot_bp.route('/devices/<device_id>', methods=['DELETE'])
@token_required
@roles_allowed('admin')
def delete_iot_device(device_id):
    try:
        db = get_db()
        device = db.iot_devices.find_one({"_id": ObjectId(device_id)})
        if not device:
            return jsonify({"error": "IoT device not found"}), 404
        db.iot_devices.delete_one({"_id": ObjectId(device_id)})
        db.iot_logs.insert_one({
            "device_code": device["device_code"],
            "device_name": device["name"],
            "event": "Virtual IoT node removed",
            "level": "warning",
            "timestamp": _now_iso(),
        })
        return jsonify({"message": "Device removed"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
