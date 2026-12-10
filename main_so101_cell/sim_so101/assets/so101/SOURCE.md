# 출처

- `so101_new_calib.urdf`, `LICENSE`: [TheRobotStudio/SO-ARM100](https://github.com/TheRobotStudio/SO-ARM100) `Simulation/SO101/`, 커밋 `141aea7` (2026-11-21), Apache-2.0. 고치지 않은 원본이다.
- 메시(STL, 약 19 MB)는 넣지 않았다. 데스크톱 `~/tools/SO-ARM100`(sparse clone, 같은 커밋)에 있다. Isaac으로 불러올 때는 그 폴더의 URDF를 쓴다(메시가 상대 경로).
- 이슈 #146(new_calib URDF): `<hardwareInterface>` 태그, 쓸모없는 `gripper_frame_joint`, pan 관절이 "깨져 보인다"는 지적. 이 저장소의 정기구학은 최상위 `<joint>`만 읽어 앞의 두 개는 영향이 없고, pan 관절은 정상이다(테스트: 0 자세 손끝, 시연 29개 일관성).
- 시뮬에서는 관절 한계만 실물 캘리브레이션 범위로 넓힌 사본을 쓴다(`tools/make_wide_urdf.py`, LOG-020). 사본은 데스크톱 `~/isaac_runs/so101_urdf/`에 만들고 Git에는 넣지 않는다.
