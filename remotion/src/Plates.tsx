import React from "react";
import {
  AbsoluteFill,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type {PlateProps, Word} from "./words";

const activeLine = (words: Word[], time: number): Word[] => {
  const index = words.findIndex((word) => time >= word.start && time < word.end);
  const at = index === -1 ? words.length - 1 : index;
  const from = Math.max(0, at - 1);
  return words.slice(from, from + 3);
};

export const Plates: React.FC<PlateProps> = ({kicker, title, words}) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  const time = frame / fps;
  const enter = spring({frame, fps, config: {damping: 14, stiffness: 120}});
  const kickerY = interpolate(enter, [0, 1], [-180, 0]);
  const titleX = interpolate(enter, [0, 1], [220, 0]);
  const line = activeLine(words, time);

  return (
    <AbsoluteFill style={{background: "#101014", color: "#f6f1e6", fontFamily: '"DejaVu Sans", sans-serif'}}>
      <div
        style={{
          position: "absolute",
          top: 150,
          left: 70,
          transform: `translateY(${kickerY}px)`,
          background: "#ffd15a",
          color: "#16130c",
          fontSize: 42,
          fontWeight: 700,
          letterSpacing: 2,
          padding: "18px 28px",
          borderRadius: 18,
        }}
      >
        {kicker}
      </div>
      <div
        style={{
          position: "absolute",
          top: 280,
          left: 70,
          right: 70,
          transform: `translateX(${titleX}px)`,
          fontSize: 92,
          fontWeight: 800,
          lineHeight: 0.95,
        }}
      >
        {title}
      </div>
      <div
        style={{
          position: "absolute",
          left: 0,
          right: 0,
          top: 760,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            width: 420,
            height: 420,
            borderRadius: "50%",
            background: "#111",
            boxShadow: "0 30px 60px rgba(0,0,0,0.35)",
            position: "relative",
          }}
        >
          <span style={{position: "absolute", width: 54, height: 54, borderRadius: "50%", background: "#ffd15a", left: 118, top: 150}} />
          <span style={{position: "absolute", width: 54, height: 54, borderRadius: "50%", background: "#ffd15a", right: 118, top: 150}} />
        </div>
        <div
          style={{
            position: "absolute",
            width: 120,
            height: 90,
            borderRadius: 16,
            background: "#f4f4f4",
            right: 250,
            top: 250,
          }}
        />
      </div>
      <div
        style={{
          position: "absolute",
          left: 60,
          right: 60,
          bottom: 220,
          display: "flex",
          justifyContent: "center",
          gap: 22,
          fontSize: 64,
          fontWeight: 800,
        }}
      >
        {line.map((word) => {
          const on = time >= word.start && time < word.end + 0.04;
          return (
            <span key={`${word.start}-${word.word}`} style={{color: on ? "#ffd15a" : "#f6f1e6"}}>
              {word.word}
            </span>
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
