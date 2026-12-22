#!/bin/bash
# Build Pangolin and ORB-SLAM3 (RGB-D) for the external pipeline of FROZEN_RULES_v4_pose.md 23.5, inside WSL, under
# ~/ext (outside the experiment tree).  Low priority (nice, -j6) so the GPU queue's CPU side is not starved.
#   bash build_orbslam3.sh            -> ~/ext/ORB_SLAM3/Examples/RGB-D/rgbd_tum, log ~/ext/build.log
# Pinned sources: Pangolin v0.9.3, ORB_SLAM3 v1.0 (commit recorded in ~/ext/VERSIONS.txt).
set -uo pipefail
E="$HOME/ext"
mkdir -p "$E"
cd "$E" || exit 1
J=6
NICE="nice -n 15"
POL="-DCMAKE_POLICY_VERSION_MINIMUM=3.5"
{
echo "=== start $(date -Is)"
[ -d Pangolin ] || git clone -q --depth 1 --branch v0.9.3 https://github.com/stevenlovegrove/Pangolin.git || exit 1
grep -rl -- "-Werror" Pangolin --include=CMakeLists.txt --include=*.cmake | xargs -r sed -i "s/-Werror//g"
[ -d ORB_SLAM3 ] || git clone -q https://github.com/UZ-SLAMLab/ORB_SLAM3.git || exit 1
(cd ORB_SLAM3 && git checkout -q v1.0-release 2>/dev/null || true)
{ echo "Pangolin $(cd Pangolin && git rev-parse HEAD)"; echo "ORB_SLAM3 $(cd ORB_SLAM3 && git rev-parse HEAD)"; } > VERSIONS.txt
cat VERSIONS.txt
# Pangolin (no Python bindings, no video I/O extras)
if [ ! -f Pangolin/build/libpango_display.so ] && [ ! -f "$E/pangolin_install/lib/libpango_display.so" ]; then
  mkdir -p Pangolin/build && cd Pangolin/build || exit 1
  $NICE cmake .. $POL -DCMAKE_BUILD_TYPE=Release -DBUILD_PANGOLIN_PYTHON=OFF -DBUILD_EXAMPLES=OFF -DBUILD_TESTS=OFF \
      -DBUILD_TOOLS=OFF -DCMAKE_INSTALL_PREFIX="$E/pangolin_install" || exit 1
  $NICE make -j$J || exit 1
  make install || exit 1
  cd "$E" || exit 1
fi
# ORB-SLAM3: C++17 (Pangolin 0.9 needs it); cmake policy minimum for cmake 4
cd ORB_SLAM3 || exit 1
# headless (WSL): the RGB-D TUM example without the Pangolin viewer; real-time pacing kept
sed -i 's/ORB_SLAM3::System::RGBD,true/ORB_SLAM3::System::RGBD,false/' Examples/RGB-D/rgbd_tum.cc
sed -i 's/-std=c++11/-std=c++17/g; s/CXX_STANDARD 11/CXX_STANDARD 17/g' CMakeLists.txt
# 23.13: also save the trajectory of the biggest map (ORB-SLAM3's own multi-map rule, SaveTrajectoryEuRoC) after the TUM
# save; output only, the tracking and the library are unchanged
grep -q 'CameraTrajectory_biggest_map.txt' Examples/RGB-D/rgbd_tum.cc || sed -i \
  's|^\( *\)SLAM.SaveKeyFrameTrajectoryTUM("KeyFrameTrajectory.txt");.*$|&\n\1SLAM.SaveTrajectoryEuRoC("CameraTrajectory_biggest_map.txt");|' \
  Examples/RGB-D/rgbd_tum.cc
# C++17 forbids ++ on bool (LoopClosing::mnFullBAIdx is used as a counter): the usual fix, declare it int
sed -i 's/bool mnFullBAIdx;/int mnFullBAIdx;/' include/LoopClosing.h
sed -i 's/check_cxx_compiler_flag("-std=c++11" COMPILER_SUPPORTS_CXX11)/set(COMPILER_SUPPORTS_CXX11 TRUE)/' CMakeLists.txt
for d in Thirdparty/DBoW2 Thirdparty/g2o Thirdparty/Sophus; do
  if [ ! -d "$d/build" ] || [ -z "$(ls "$d/lib" 2>/dev/null)" ]; then
    mkdir -p "$d/build" && (cd "$d/build" && $NICE cmake .. $POL -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTS=OFF \
      -DBUILD_EXAMPLES=OFF && $NICE make -j$J) || { echo "FAIL: $d"; exit 1; }
  fi
done
[ -f Vocabulary/ORBvoc.txt ] || (cd Vocabulary && tar -xf ORBvoc.txt.tar.gz) || exit 1
mkdir -p build && cd build || exit 1
$NICE cmake .. $POL -DCMAKE_BUILD_TYPE=Release -DPangolin_DIR="$E/pangolin_install/lib/cmake/Pangolin" || exit 1
$NICE make -j$J rgbd_tum || exit 1
echo "=== done $(date -Is)"
ls -la "$E/ORB_SLAM3/Examples/RGB-D/rgbd_tum"
} >> "$E/build.log" 2>&1
tail -5 "$E/build.log"
