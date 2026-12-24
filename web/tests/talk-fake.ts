/** A pretend microphone and connection, so a talk can be tested without sound or a network. */

import type { Page } from '@playwright/test';

export interface TalkEvent {
  type: string;
  delta?: string;
  delegation?: { id: string };
}

interface Pretend {
  sent: unknown[];
  micOn: () => boolean;
  tell: (event: TalkEvent) => void;
  hangUp: () => void;
}

declare global {
  interface Window {
    talk: Pretend;
  }
}

export async function pretendToTalk(page: Page, allowed = true): Promise<void> {
  await page.addInitScript((microphone) => {
    class Channel {
      readyState = 'connecting';
      onmessage: ((event: { data: string }) => void) | null = null;
      onclose: (() => void) | null = null;
      send(text: string) {
        window.talk.sent.push(JSON.parse(text));
      }
      close() {
        if (this.readyState === 'closed') return;
        this.readyState = 'closed';
        this.onclose?.();
      }
    }
    const channel = new Channel();
    class Connection extends EventTarget {
      iceGatheringState = 'complete';
      connectionState = 'new';
      localDescription: { sdp: string } | null = null;
      createDataChannel = () => channel;
      addTrack = () => undefined;
      close = () => undefined;
      createOffer = () => Promise.resolve({ type: 'offer', sdp: 'v=0 a made-up offer for tests' });
      setLocalDescription = (offer: { sdp: string }) => {
        this.localDescription = offer;
        return Promise.resolve();
      };
      setRemoteDescription = () => {
        channel.readyState = 'open';
        return Promise.resolve();
      };
    }
    let track: MediaStreamTrack | undefined;
    Object.defineProperty(window, 'RTCPeerConnection', { value: Connection });
    navigator.mediaDevices.getUserMedia = () => {
      if (!microphone) return Promise.reject(new DOMException('No', 'NotAllowedError'));
      const { stream } = new AudioContext().createMediaStreamDestination();
      track = stream.getAudioTracks()[0];
      return Promise.resolve(stream);
    };
    window.talk = {
      sent: [],
      micOn: () => track?.readyState === 'live',
      tell: (event) => channel.onmessage?.({ data: JSON.stringify(event) }),
      hangUp: () => channel.close(),
    };
  }, allowed);
}

export const tell = (page: Page, ...events: TalkEvent[]): Promise<void> =>
  page.evaluate((all) => all.forEach((event) => window.talk.tell(event)), events);
