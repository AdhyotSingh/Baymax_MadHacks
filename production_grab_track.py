#!/usr/bin/env python3
import asyncio
import cv2
import numpy as np
import socket
import json
import time
import sys
from collections import deque
from scipy.spatial import distance
from scipy.optimize import minimize
from filterpy.kalman import KalmanFilter

sys.path.append('/Users/revanshphull/spoovis')
from modules.intelligent_vision import IntelligentVision
from modules.audio import AudioSystem
from modules.kinematics import compute_inverse_kinematics

PI_IP = "10.141.54.76"
PI_PORT = 5005

FISH_KEY = '8e0b7ada0d4e457e9a00a3e7d6e595ca'
FISH_REF = 'b545c585f631496c914815291da4e893'

WORKSPACE = {'x': (120, 280), 'y': (-150, 150), 'z': (20, 150)}
CAMERA_MATRIX = np.array([[600, 0, 320], [0, 600, 240], [0, 0, 1]], dtype=float)
DIST_COEFFS = np.zeros(5)

class RRTStar:
    def __init__(self, start, goal, obstacles, bounds, max_iter=500):
        self.start = np.array(start)
        self.goal = np.array(goal)
        self.obstacles = obstacles
        self.bounds = bounds
        self.max_iter = max_iter
        self.step_size = 20
        self.nodes = [self.start]
        self.parents = {0: None}
        self.costs = {0: 0}

    def distance(self, p1, p2):
        return np.linalg.norm(p1 - p2)

    def is_collision(self, p1, p2):
        steps = int(self.distance(p1, p2) / 5)
        for i in range(steps + 1):
            t = i / max(steps, 1)
            point = p1 + t * (p2 - p1)
            for obs in self.obstacles:
                if self.distance(point, obs[:3]) < obs[3]:
                    return True
        return False

    def nearest(self, point):
        dists = [self.distance(point, node) for node in self.nodes]
        return np.argmin(dists)

    def steer(self, from_node, to_point):
        direction = to_point - from_node
        dist = np.linalg.norm(direction)
        if dist < self.step_size:
            return to_point
        return from_node + direction / dist * self.step_size

    def near_nodes(self, node, radius=40):
        return [i for i, n in enumerate(self.nodes) if self.distance(n, node) < radius]

    def plan(self):
        for _ in range(self.max_iter):
            if np.random.random() < 0.1:
                random_point = self.goal
            else:
                random_point = np.array([
                    np.random.uniform(self.bounds['x'][0], self.bounds['x'][1]),
                    np.random.uniform(self.bounds['y'][0], self.bounds['y'][1]),
                    np.random.uniform(self.bounds['z'][0], self.bounds['z'][1])
                ])

            nearest_idx = self.nearest(random_point)
            nearest_node = self.nodes[nearest_idx]
            new_node = self.steer(nearest_node, random_point)

            if not self.is_collision(nearest_node, new_node):
                near_indices = self.near_nodes(new_node)
                min_cost = self.costs[nearest_idx] + self.distance(nearest_node, new_node)
                min_idx = nearest_idx

                for idx in near_indices:
                    if not self.is_collision(self.nodes[idx], new_node):
                        cost = self.costs[idx] + self.distance(self.nodes[idx], new_node)
                        if cost < min_cost:
                            min_cost = cost
                            min_idx = idx

                new_idx = len(self.nodes)
                self.nodes.append(new_node)
                self.parents[new_idx] = min_idx
                self.costs[new_idx] = min_cost

                for idx in near_indices:
                    if not self.is_collision(new_node, self.nodes[idx]):
                        new_cost = min_cost + self.distance(new_node, self.nodes[idx])
                        if new_cost < self.costs[idx]:
                            self.parents[idx] = new_idx
                            self.costs[idx] = new_cost

                if self.distance(new_node, self.goal) < self.step_size:
                    goal_idx = len(self.nodes)
                    self.nodes.append(self.goal)
                    self.parents[goal_idx] = new_idx
                    self.costs[goal_idx] = min_cost + self.distance(new_node, self.goal)
                    return self.extract_path(goal_idx)

        nearest_to_goal = min(range(len(self.nodes)),
                            key=lambda i: self.distance(self.nodes[i], self.goal))
        return self.extract_path(nearest_to_goal)

    def extract_path(self, goal_idx):
        path = []
        current = goal_idx
        while current is not None:
            path.append(self.nodes[current])
            current = self.parents[current]
        return path[::-1]

class ObjectTracker:
    def __init__(self):
        self.kf = KalmanFilter(dim_x=4, dim_z=2)
        self.kf.F = np.array([[1, 0, 1, 0], [0, 1, 0, 1], [0, 0, 1, 0], [0, 0, 0, 1]])
        self.kf.H = np.array([[1, 0, 0, 0], [0, 1, 0, 0]])
        self.kf.R *= 10
        self.kf.P *= 1000
        self.kf.Q *= 0.1
        self.initialized = False

    def update(self, measurement):
        if measurement is None:
            if self.initialized:
                self.kf.predict()
                return self.kf.x[:2].astype(int)
            return None

        if not self.initialized:
            self.kf.x = np.array([measurement[0], measurement[1], 0, 0])
            self.initialized = True
        else:
            self.kf.predict()
            self.kf.update(measurement)

        return self.kf.x[:2].astype(int)

class VisualServoing:
    def __init__(self):
        self.lambda_gain = 0.5
        self.depth = 0.5

    def compute_interaction_matrix(self, x, y, Z):
        L = np.array([
            [-1/Z, 0, x/Z, x*y, -(1+x**2), y],
            [0, -1/Z, y/Z, 1+y**2, -x*y, -x]
        ])
        return L

    def compute_velocity(self, current_pixels, desired_pixels):
        error = np.array(desired_pixels) - np.array(current_pixels)

        x = (current_pixels[0] - 320) / 600
        y = (current_pixels[1] - 240) / 600

        L = self.compute_interaction_matrix(x, y, self.depth)
        L_inv = np.linalg.pinv(L)

        velocity = -self.lambda_gain * L_inv @ error
        return velocity

class ColorDetector:
    def __init__(self):
        self.green_lower = np.array([35, 50, 50])
        self.green_upper = np.array([85, 255, 255])
        self.blue_lower = np.array([90, 80, 80])
        self.blue_upper = np.array([140, 255, 255])

    def detect(self, frame, lower, upper):
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, lower, upper)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if contours:
            c = max(contours, key=cv2.contourArea)
            if cv2.contourArea(c) > 800:
                M = cv2.moments(c)
                if M["m00"]:
                    cx = int(M["m10"] / M["m00"])
                    cy = int(M["m01"] / M["m00"])
                    return (cx, cy), c
        return None, None

class RobotController:
    def __init__(self, ip, port):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.ip = ip
        self.port = port
        self.position_history = deque(maxlen=10)

    def send(self, cmd):
        cmd_clean = {k: int(v) if isinstance(v, (np.integer, np.int64)) else v for k, v in cmd.items()}
        self.sock.sendto(json.dumps(cmd_clean).encode(), (self.ip, self.port))

    async def smooth_move(self, path):
        for point in path:
            x, y, z = [int(p) for p in point]
            self.send({"cmd": "MOVE", "x": x, "y": y, "z": z})
            self.position_history.append((x, y, z))
            await asyncio.sleep(0.05)

    async def grab(self):
        self.send({"cmd": "GRAB"})
        await asyncio.sleep(1.5)

    async def release(self):
        self.send({"cmd": "RELEASE"})
        await asyncio.sleep(1.0)

    def rotate(self, angle):
        self.send({"cmd": "ROTATE", "angle": int(angle)})

class ProductionSystem:
    def __init__(self):
        self.vision = IntelligentVision()
        self.vision.init_camera(0)
        self.audio = AudioSystem(FISH_KEY, FISH_REF)
        self.robot = RobotController(PI_IP, PI_PORT)
        self.detector = ColorDetector()
        self.servo = VisualServoing()

        self.green_tracker = ObjectTracker()
        self.blue_tracker = ObjectTracker()
        self.person_tracker = ObjectTracker()

        self.running = True
        self.mode = 'idle'
        self.obstacles = []

        print("Production system initialized")

    def pixel_to_robot(self, px, py, z_mm=100):
        center_x = 320
        center_y = 240

        pixel_to_mm = 1.25
        camera_height_mm = 500

        dx_pixels = px - center_x
        dy_pixels = py - center_y

        height_ratio = max((camera_height_mm - z_mm) / camera_height_mm, 0.1)

        dx_mm = dx_pixels * pixel_to_mm / height_ratio
        dy_mm = dy_pixels * pixel_to_mm / height_ratio

        robot_x = int(dx_mm + 200)
        robot_y = int(dy_mm)
        robot_z = int(z_mm)

        robot_x = np.clip(robot_x, WORKSPACE['x'][0], WORKSPACE['x'][1])
        robot_y = np.clip(robot_y, WORKSPACE['y'][0], WORKSPACE['y'][1])
        robot_z = np.clip(robot_z, WORKSPACE['z'][0], WORKSPACE['z'][1])

        return robot_x, robot_y, robot_z

    def calculate_rotation_to_person(self, person_pixel_x):
        center_x = 320
        pixel_offset = person_pixel_x - center_x

        angle_per_pixel = 0.5
        rotation_angle = pixel_offset * angle_per_pixel

        rotation_angle = np.clip(rotation_angle, -150, 150)
        return int(rotation_angle)

    async def plan_and_execute(self, start, goal):
        rrt = RRTStar(start, goal, self.obstacles, WORKSPACE)
        path = rrt.plan()

        if len(path) > 2:
            smoothed = self.smooth_path(path)
            await self.robot.smooth_move(smoothed)
        else:
            await self.robot.smooth_move(path)

    def smooth_path(self, path, iterations=50):
        if len(path) < 3:
            return path

        smoothed = [path[0]] + path[1:-1] + [path[-1]]

        for _ in range(iterations):
            for i in range(1, len(smoothed) - 1):
                prev = np.array(smoothed[i - 1])
                curr = np.array(smoothed[i])
                next_p = np.array(smoothed[i + 1])

                smoothed[i] = list(0.5 * curr + 0.25 * prev + 0.25 * next_p)

        return smoothed

    async def grab_sequence(self):
        await self.audio.speak("Starting precision grab sequence")

        for _ in range(3):
            frame = self.vision.get_latest_frame()
            if frame is not None:
                break
            await asyncio.sleep(0.1)

        if frame is None:
            print("❌ No camera frame")
            self.mode = 'idle'
            return

        green_pos, green_contour = self.detector.detect(frame,
                                                        self.detector.green_lower,
                                                        self.detector.green_upper)

        if green_pos:
            print(f"✅ Green detected at {green_pos}")
            await self.audio.speak("Targeting green object")
            target_x, target_y, _ = self.pixel_to_robot(*green_pos, 100)
            print(f"   Target: ({target_x}, {target_y}, 100)")

            current = self.robot.position_history[-1] if self.robot.position_history else (200, 0, 100)

            await self.plan_and_execute(current, (target_x, target_y, 100))
            await asyncio.sleep(0.3)

            await self.plan_and_execute((target_x, target_y, 100), (target_x, target_y, 25))
            await self.robot.grab()

            await self.plan_and_execute((target_x, target_y, 25), (target_x, target_y, 120))
            await self.robot.release()
            print("✅ Green grabbed")
        else:
            print("⚠️ No green object detected")

        await asyncio.sleep(0.5)

        for _ in range(3):
            frame = self.vision.get_latest_frame()
            if frame is not None:
                break
            await asyncio.sleep(0.1)

        blue_pos, blue_contour = self.detector.detect(frame,
                                                      self.detector.blue_lower,
                                                      self.detector.blue_upper)

        if blue_pos:
            print(f"✅ Blue detected at {blue_pos}")
            await self.audio.speak("Targeting blue object")
            target_x, target_y, _ = self.pixel_to_robot(*blue_pos, 100)
            print(f"   Target: ({target_x}, {target_y}, 100)")

            current = self.robot.position_history[-1] if self.robot.position_history else (200, 0, 100)

            await self.plan_and_execute(current, (target_x, target_y, 100))
            await asyncio.sleep(0.3)

            await self.plan_and_execute((target_x, target_y, 100), (target_x, target_y, 25))
            await self.robot.grab()

            await self.plan_and_execute((target_x, target_y, 25), (target_x, target_y, 120))
            print("✅ Blue grabbed")

            self.mode = 'tracking'
            await self.audio.speak("Now tracking person. Press T to activate tracking")
        else:
            print("⚠️ No blue object detected")
            self.mode = 'idle'

    async def track_person(self):
        frame = self.vision.get_latest_frame()
        if frame is None:
            return

        objs = self.vision.detect_objects(frame, confidence_threshold=0.6)
        person_pos = None

        for obj in objs:
            if obj.class_name == "person":
                person_pos = obj.center
                break

        tracked_pos = self.person_tracker.update(person_pos)

        if tracked_pos is not None:
            try:
                velocity = self.servo.compute_velocity(tracked_pos, (320, 240))

                rotation = self.calculate_rotation_to_person(int(tracked_pos[0]))
                self.robot.rotate(rotation)

                current = self.robot.position_history[-1] if self.robot.position_history else (200, 0, 120)
                target_x, target_y, _ = self.pixel_to_robot(int(tracked_pos[0]), int(tracked_pos[1]), 120)

                dx = int(target_x - current[0])
                dy = int(target_y - current[1])

                if abs(dx) > 10 or abs(dy) > 10:
                    next_x = int(current[0] + dx * 0.4)
                    next_y = int(current[1] + dy * 0.4)

                    next_x = int(np.clip(next_x, WORKSPACE['x'][0], WORKSPACE['x'][1]))
                    next_y = int(np.clip(next_y, WORKSPACE['y'][0], WORKSPACE['y'][1]))

                    self.robot.send({"cmd": "MOVE", "x": next_x, "y": next_y, "z": 120})
                    self.robot.position_history.append((next_x, next_y, 120))
            except Exception as e:
                print(f"⚠️ Tracking error: {e}")

    async def run(self):
        await self.audio.speak("Production system online. Press G to grab objects, or T to track person")

        print("\n" + "="*70)
        print("CONTROLS:")
        print("  G - Start grab sequence")
        print("  T - Toggle person tracking")
        print("  Q - Quit")
        print("="*70 + "\n")

        while self.running:
            frame = self.vision.get_latest_frame()
            if frame is None:
                await asyncio.sleep(0.01)
                continue

            green_pos, green_c = self.detector.detect(frame, self.detector.green_lower, self.detector.green_upper)
            blue_pos, blue_c = self.detector.detect(frame, self.detector.blue_lower, self.detector.blue_upper)

            if green_pos:
                tracked_green = self.green_tracker.update(green_pos)
                if tracked_green is not None:
                    cv2.circle(frame, tuple(tracked_green), 20, (0, 255, 0), -1)
                    cv2.drawContours(frame, [green_c], -1, (0, 255, 0), 3)
                    rx, ry, rz = self.pixel_to_robot(*green_pos, 100)
                    cv2.putText(frame, f"G: ({rx},{ry},{rz})", (green_pos[0]+25, green_pos[1]-25),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)

            if blue_pos:
                tracked_blue = self.blue_tracker.update(blue_pos)
                if tracked_blue is not None:
                    cv2.circle(frame, tuple(tracked_blue), 20, (255, 0, 0), -1)
                    cv2.drawContours(frame, [blue_c], -1, (255, 0, 0), 3)
                    rx, ry, rz = self.pixel_to_robot(*blue_pos, 100)
                    cv2.putText(frame, f"B: ({rx},{ry},{rz})", (blue_pos[0]+25, blue_pos[1]-25),
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)

            if self.mode == 'tracking':
                await self.track_person()

                objs = self.vision.detect_objects(frame, confidence_threshold=0.6)
                for obj in objs:
                    if obj.class_name == "person":
                        x, y, w, h = obj.bbox
                        cx, cy = obj.center
                        cv2.rectangle(frame, (x, y), (x+w, y+h), (0, 255, 255), 3)
                        cv2.circle(frame, (cx, cy), 10, (0, 255, 255), -1)
                        rx, ry, rz = self.pixel_to_robot(cx, cy, 120)
                        rotation = self.calculate_rotation_to_person(cx)
                        cv2.putText(frame, f"Person: ({rx},{ry},{rz}) R:{rotation}", (x, y-10),
                                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
                        break

            cv2.rectangle(frame, (5, 5), (450, 150), (0, 0, 0), -1)
            cv2.rectangle(frame, (5, 5), (450, 150), (0, 255, 0), 2)

            cv2.putText(frame, f"MODE: {self.mode.upper()}", (15, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
            cv2.putText(frame, "CONTROLS:", (15, 70), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            cv2.putText(frame, "G - Start Grab", (15, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(frame, "T - Track Person", (15, 115), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
            cv2.putText(frame, "Q - Quit", (15, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)

            cv2.imshow("Production - Press G to start!", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord('q'):
                self.running = False
            elif key == ord('g'):
                if self.mode != 'grabbing':
                    print("\n🚀 Starting grab sequence...")
                    self.mode = 'grabbing'
                    asyncio.create_task(self.grab_sequence())
            elif key == ord('t'):
                if self.mode != 'tracking':
                    print("\n👁️ Tracking person...")
                    self.mode = 'tracking'
                else:
                    print("\n⏸️ Stopping tracking")
                    self.mode = 'idle'

            await asyncio.sleep(0.001)

        cv2.destroyAllWindows()
        await self.audio.close()

async def main():
    system = ProductionSystem()
    await system.run()

if __name__ == "__main__":
    asyncio.run(main())
