import React from "react";
import {AbsoluteFill, useCurrentFrame, useVideoConfig} from "remotion";
import {ThreeCanvas} from "@remotion/three";

export const Scene3D: React.FC = () => {
  const frame = useCurrentFrame();
  const {width, height} = useVideoConfig();
  const turn = frame * 0.025;

  return (
    <AbsoluteFill style={{background: "#101014"}}>
      <ThreeCanvas width={width} height={height} camera={{position: [0, 0.35, 4.4], fov: 38}}>
        <ambientLight intensity={0.45} />
        <directionalLight position={[2.2, 3.4, 4]} intensity={1.4} />
        <group rotation={[0, turn, 0]}>
          <mesh>
            <sphereGeometry args={[0.86, 40, 40]} />
            <meshStandardMaterial color="#141414" roughness={0.4} />
          </mesh>
          <mesh position={[-0.28, 0.12, 0.74]}>
            <sphereGeometry args={[0.11, 20, 20]} />
            <meshStandardMaterial color="#ffd15a" emissive="#ffb000" emissiveIntensity={0.7} />
          </mesh>
          <mesh position={[0.28, 0.12, 0.74]}>
            <sphereGeometry args={[0.11, 20, 20]} />
            <meshStandardMaterial color="#ffd15a" emissive="#ffb000" emissiveIntensity={0.7} />
          </mesh>
        </group>
        <mesh position={[1.2, -0.7, 0.35]} rotation={[0.1, -turn, 0]}>
          <cylinderGeometry args={[0.3, 0.24, 0.46, 28]} />
          <meshStandardMaterial color="#f7f7f7" roughness={0.35} />
        </mesh>
      </ThreeCanvas>
    </AbsoluteFill>
  );
};
