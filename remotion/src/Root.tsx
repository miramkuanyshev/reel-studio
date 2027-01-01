import React from "react";
import {Composition} from "remotion";
import {Plates} from "./Plates";
import {Scene3D} from "./Scene3D";
import {sampleWords, wordsEnd, type PlateProps} from "./words";

const FPS = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <>
      <Composition
        id="Plates"
        component={Plates}
        durationInFrames={FPS * 2}
        fps={FPS}
        width={1080}
        height={1920}
        defaultProps={{
          kicker: "утро",
          title: "Одна фраза",
          words: sampleWords,
        } satisfies PlateProps}
        calculateMetadata={({props}) => {
          const seconds = Math.max(2, wordsEnd(props.words));
          return {durationInFrames: Math.ceil(seconds * FPS)};
        }}
      />
      <Composition
        id="Scene3D"
        component={Scene3D}
        durationInFrames={FPS * 2}
        fps={FPS}
        width={1080}
        height={1920}
      />
    </>
  );
};
