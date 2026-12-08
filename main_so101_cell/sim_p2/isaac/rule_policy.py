"""규칙 기반 잡기 ①-a (정답 자세, 06 문서 5절) — Isaac Sim 6.2 예제 상태 기계를 우리 장면에 연결한다.

상태 기계 자체는 Isaac 예제(`isaacsim.robot_motion.examples.manipulation.PickPlaceController`)를 그대로 쓴다:
APPROACH_PICK → DESCEND_PICK → GRASP → LIFT → APPROACH_PLACE → DESCEND_PLACE → RELEASE → RETREAT → DONE.
팔 경로는 cuMotion RMPflow(장애물 회피 반응형 제어), 그리퍼는 손가락 관절 위치 제어.

이 파일이 더하는 것:
- 잡기 방향: block은 90°마다 같은 모양 → 부품 yaw를 [-45°, 45°)로 접어서 손목 회전을 가장 적게 한다.
- 잡는 높이·허용 오차를 `config/p2.yaml`의 `rule_policy`에서 받는다 (얇은 부품 8 mm 대응).

데스크톱 Isaac 환경에서만 import 한다. 확장 `isaacsim.robot_motion.examples`를 먼저 켜야 한다(`enable_examples_extension`).
"""

from __future__ import annotations

import math

import numpy as np
import warp as wp

from p2core.geometry import quat_mul_wxyz, yaw_quat_wxyz

EXAMPLES_EXT = "isaacsim.robot_motion.examples"


def enable_examples_extension() -> None:
    import omni.kit.app

    manager = omni.kit.app.get_app().get_extension_manager()
    if not manager.is_extension_enabled(EXAMPLES_EXT):
        manager.set_extension_enabled_immediate(EXAMPLES_EXT, True)


def fold_yaw_quarter_rad(yaw_rad: float) -> float:
    """정사각 부품: yaw를 90° 주기로 접어 [-45°, 45°)로. 같은 모양이므로 가장 가까운 잡기 방향을 고른다."""
    quarter = math.pi / 2.0
    return (yaw_rad + quarter / 2.0) % quarter - quarter / 2.0


class RulePickPlace:
    """정답 부품 자세로 집어 트레이에 놓는 규칙 기반 정책 (한 에피소드에 한 번 `reset`)."""

    def __init__(self, cfg: dict, robot_prim_path: str, exclude_from_planning: list[str]) -> None:
        import isaacsim.robot_motion.experimental.motion_generation as mg
        from isaacsim.robot_motion.cumotion import RmpFlowController, load_cumotion_supported_robot
        from isaacsim.robot_motion.examples.manipulation import ManipulationScenario
        from isaacsim.robot_motion.examples.manipulation.controllers import (
            GripperCommand,
            JointGripperController,
            PickPlaceController,
        )

        self._mg = mg
        self.rc = cfg["rule_policy"]
        self.scenario = ManipulationScenario("franka", robot_prim_path=robot_prim_path)
        self.scenario.bind_existing_robot()  # 장면이 이미 로봇을 만들었다 → 자세·기본 상태를 건드리지 않는다
        self.scenario.initialize_world_binding(exclude_from_planning)
        config = self.scenario.robot_config
        cumotion_robot = load_cumotion_supported_robot(config.name)
        site_space = cumotion_robot.robot_description.tool_frame_names()
        tool_frame = config.tool.controller_frame
        arm = RmpFlowController(
            cumotion_robot=cumotion_robot,
            cumotion_world_interface=self.scenario.world_interface,
            robot_joint_space=self.scenario.joint_space,
            robot_site_space=site_space,
            tool_frame=tool_frame,
        )
        g = config.gripper
        common = dict(
            robot_joint_space=self.scenario.joint_space, joint_names=g.joint_names,
            open_positions=g.open_positions, closed_positions=g.closed_positions,
            position_tolerance=g.position_tolerance, velocity_tolerance=g.velocity_tolerance,
            minimum_close_fraction=g.minimum_close_fraction,
        )
        self.finger_names = list(g.joint_names)
        self.controller = PickPlaceController(
            arm_controller=arm,
            gripper_open_controller=JointGripperController(**common, command=GripperCommand.OPEN),
            gripper_close_controller=JointGripperController(**common, command=GripperCommand.CLOSE),
            robot_site_space=site_space,
            tool_frame=tool_frame,
            controller_to_grasp_position=config.tool.controller_to_grasp_position,
            controller_to_grasp_orientation=config.tool.controller_to_grasp_orientation,
            grasp_orientation=config.grasp_orientation,
            approach_height=self.rc["approach_height_m"],
            lift_height=self.rc["lift_height_m"],
            position_tolerance=self.rc["position_tolerance_m"],
            grasp_position_tolerance=self.rc["grasp_position_tolerance_m"],
            gripper_dwell=self.rc["gripper_dwell_s"],
        )
        self._down = np.asarray(config.grasp_orientation, dtype=np.float64)  # 손이 아래를 보는 자세 (wxyz)
        self.t = 0.0

    def reset(self, part_world_xyz: np.ndarray, part_yaw_rad: float, place_world_xyz: np.ndarray) -> None:
        """잡을 곳·놓을 곳을 정한다. 위치는 부품 중심(월드, m), 잡기 높이 보정은 설정값."""
        mg = self._mg
        grasp_q = quat_mul_wxyz(yaw_quat_wxyz(fold_yaw_quarter_rad(part_yaw_rad)), self._down)
        pick = np.asarray(part_world_xyz, dtype=np.float64) + [0.0, 0.0, self.rc["grasp_z_offset_m"]]
        place = np.asarray(place_world_xyz, dtype=np.float64) + [0.0, 0.0, self.rc["place_z_offset_m"]]
        goals = mg.RobotState(
            sites=mg.SpatialState.from_name(
                spatial_space=["pick", "place"],
                positions=(["pick", "place"], wp.array([pick, place], dtype=wp.float32, device="cpu")),
                orientations=(["pick", "place"], wp.array([grasp_q, grasp_q], dtype=wp.float32, device="cpu")),
            )
        )
        self.t = 0.0
        self.scenario.sync_world()
        if not self.controller.reset(self.scenario.read_robot_state(), goals, self.t):
            raise RuntimeError(f"상태 기계 reset 실패: {self.controller.failure_reason}")

    def step(self, dt: float) -> None:
        """물리 한 스텝마다 부른다: 현재 상태를 읽고 관절 목표를 보낸다."""
        self.t += dt
        self.scenario.sync_world()
        desired = self.controller.forward(self.scenario.read_robot_state(), None, self.t)
        self.scenario.apply_robot_state(desired)

    @property
    def phase(self) -> str:
        return self.controller.phase.name

    @property
    def done(self) -> bool:
        return self.controller.is_done

    @property
    def failed(self) -> bool:
        return self.controller.failed

    @property
    def failure_reason(self) -> str | None:
        return self.controller.failure_reason

    def finger_positions_m(self) -> np.ndarray:
        art = self.scenario.articulation
        idx = [list(art.dof_names).index(n) for n in self.finger_names]
        return art.get_dof_positions().numpy()[0][idx]

    def grasp_point_world(self) -> np.ndarray:
        """손가락 사이 잡기 지점(월드, m) — '그리퍼가 부품에서 떨어졌나' 판정용."""
        from isaacsim.core.experimental.utils import transform as transform_utils

        pos, quat = self.scenario.read_tool_pose()
        offset = self.scenario.robot_config.tool.controller_to_grasp_position
        return transform_utils.transform_local_to_world(offset, pos[0], quat[0], dtype=wp.float64, device="cpu").numpy()
