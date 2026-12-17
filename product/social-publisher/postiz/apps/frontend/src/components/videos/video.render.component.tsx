import { createContext, FC, useCallback, useContext, useEffect } from 'react';
import { useFetch } from '@gitroom/helpers/utils/custom.fetch';
import { useLaunchStore } from '@gitroom/frontend/components/new-launch/store';

// The bundled Postiz snapshot does not include its optional AI-video provider
// modules. Keep the core scheduler buildable; video generation remains
// unavailable until those provider packages are added back.
const videosList: Array<{ identifier: string; Component: FC }> = [];

const VideoFunctionWrapper = createContext({ identifier: '' });

export const useVideoFunction = () => {
  const { identifier } = useContext(VideoFunctionWrapper);
  const fetch = useFetch();
  return useCallback(async (funcName: string, params: any) => (
    await fetch('/media/video/function', {
      method: 'POST',
      body: JSON.stringify({ identifier, functionName: funcName, params }),
      headers: { 'Content-Type': 'application/json' },
    })
  ).json(), [identifier]);
};

export const VideoWrapper: FC<{ identifier: string }> = ({ identifier }) => {
  const setActivateExitButton = useLaunchStore((state) => state.setActivateExitButton);
  useEffect(() => {
    setActivateExitButton(false);
    return () => setActivateExitButton(true);
  }, [setActivateExitButton]);
  const Component = videosList.find((video) => video.identifier === identifier)?.Component;
  if (!Component) return null;
  return <VideoFunctionWrapper.Provider value={{ identifier }}><Component /></VideoFunctionWrapper.Provider>;
};
