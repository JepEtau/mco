from pprint import pprint
from queue import Queue
import subprocess
from threading import Event, Thread
import numpy as np
from hytils import  lightgreen, purple
from nn_inference.resource_mgr import McoFrame
from denc import (
    np_to_float32,
    np_to_uint16,

)
from processing.effects import (
    apply_final_effects,
    apply_upscale_effects,
)
from processing.watermark import add_watermark
from scene.filters import do_watermark
from scene.src_scene import SrcScene
from utils.mco_types import ChapterVideo, Scene
from utils.mco_utils import (
    get_target_video,
    is_last_scene,
)


class LrEncoderThread(Thread):
    def __init__(
        self,
        scene: Scene,
        e_subprocess: subprocess.Popen,
        verbose: bool,
    ):
        super().__init__(name="encoder")
        self.verbose: bool = verbose
        self.e_index: int = 0
        self.scene: Scene = scene
        self.e_subprocess: subprocess.Popen = e_subprocess
        self.watermark: bool = do_watermark(scene=scene)

        self._stop_event: Event = Event()
        self.in_queue: Queue = Queue(1)


    def put_frame(self, frame: McoFrame) -> bool:
        self.in_queue.put(frame)
        return True


    def run(self) -> None:
        in_queue: Queue = self.in_queue
        e_subprocess = self.e_subprocess
        verbose: bool = self.verbose

        while not self._stop_event.is_set():
            # Wait for a frame or a poison pill
            input = in_queue.get(block=True)
            if input is None or self._stop_event.is_set():
                if verbose:
                    print(purple("[V][E] Received Null tensor"))
                break

            frame: McoFrame = input

            # print(lightgreen(f"    ({self.e_index}) encode: {frame.no}, {frame.tensor.shape}, {frame.tensor.dtype}"))

            # effect are made on np.ndarray
            in_f_no: int = frame.no
            mco_frame = McoFrame(
                no=in_f_no,
                tensor=frame.tensor,
                scene=self.scene,
                src_scene_index=frame.src_scene_index,
            )

            # Watermark
            if self.watermark:
                out_img: np.ndarray = add_watermark(
                    frame=mco_frame,
                    no=in_f_no
                )
                mco_frame.tensor = out_img

            mco_frame.tensor = np_to_float32(mco_frame.tensor)


            # Apply upscale effects (loops)
            src_scene: SrcScene = frame.scene['src'].scenes()[frame.src_scene_index]
            out_f_no: int = src_scene.start + self.e_index
            out_frames = apply_upscale_effects(
                out_f_no=out_f_no,
                frame=mco_frame,
                out_i=self.e_index,
            )
            # print(f"upscale effects: {len(out_frames)}")

            # Convert to np.float
            for f in out_frames:
                f.tensor = np_to_float32(f.tensor)

            # Final effects: fades and specific to generic (overlay, title, blend)
            for out_frame in  out_frames:
                out_f_no: int = src_scene.start + self.e_index

                out_frame: McoFrame = apply_final_effects(
                    out_f_no=out_f_no,
                    frame=out_frame,
                    out_i=self.e_index
                )
                # for debug
                # if out_frames is None:
                #     self.e_subprocess.communicate(timeout=60)
                #     raise
                out_img = np_to_uint16(out_frame.tensor)
                try:
                    e_subprocess.stdin.write(out_img)
                except Exception as exc:
                    try:
                        e_subprocess.stdin.close()
                    except Exception:
                        pass
                    stderr_out = ""
                    if e_subprocess.stderr is not None:
                        stderr_out = e_subprocess.stderr.read().decode("utf-8", errors="replace")
                    print(f"Encoder write failed at e_index={self.e_index}: {type(exc).__name__}: {exc}")
                    print(f"FFmpeg stderr:\n{stderr_out}")
                    raise

                self.e_index += 1
                # print(f"sent {len(out_frames)} -> total = {self.e_index}")

                scene_shape = out_frame.tensor.shape
                # scene_dtype = out_frame.img.dtype

        # Final: Add silence
        scene = frame.scene
        if is_last_scene(frame.scene):
            ch_video: ChapterVideo = get_target_video(scene)
            if 'silence' in ch_video and ch_video['silence']:
                silence: int = ch_video['silence']
                img_black = np.zeros(scene_shape, dtype=np.uint16)
                [e_subprocess.stdin.write(img_black) for _ in range(silence)]
                self.e_index +=  silence
                if verbose:
                    print(purple(f"added silence: {silence}"))
        if verbose:
            print(purple(f"produced w/ silence: {self.e_index}"))


        stderr_bytes: bytes | None = None
        try:
            # Arbitrary timeout value
            _, stderr_bytes = e_subprocess.communicate(timeout=60)
        except:
            e_subprocess.kill()
            return False

        if stderr_bytes is not None:
            stderr = stderr_bytes.decode('utf-8)')
            # TODO: parse the output file
            if stderr != '':
                pprint(stderr)
                return False

        if verbose:
            print(purple(f"encoder: ended"))

