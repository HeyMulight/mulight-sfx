"""Serialize a Jianying draft. The destination must be a new directory."""
from pathlib import Path
import json,time,uuid

TEMPLATES=Path(__file__).resolve().parents[1]/"assets"
def uid(): return str(uuid.uuid4()).upper()
def read_json(p): return json.loads(p.read_text(encoding="utf-8-sig"))
def write_json(p,d): p.write_text(json.dumps(d, ensure_ascii=False,separators=(",",":"),allow_nan=False),encoding="utf8")

class Jianying:
    def __init__(self, root, stage, cfg, length):
        self.cfg=cfg
        self.length=length
        self.stage=stage
        self.target=root/stage.name
        TITLE=stage.name
        TARGET=self.target
        JY_ROOT=root
        FPS=cfg["fps"]
        FRAMES=length
        self.created = time.time_ns() // 1000
        self.id = uid()
        self.data = read_json(TEMPLATES / 'draft_content_template.json')
        self.data.update(id=self.id, name=TITLE, fps=float(FPS), duration=self.us(FRAMES),
                         canvas_config={'height': cfg['height'], 'width': cfg['width'], 'ratio': 'original'})
        self.data['config']['maintrack_adsorb'] = False
        self.meta = read_json(TEMPLATES / 'draft_meta_info.json')
        self.meta.update(draft_fold_path=TARGET.as_posix(), draft_name=TITLE, draft_id=self.id,
                         draft_cover='draft_cover.jpg', draft_root_path=str(JY_ROOT),
                         draft_json_file=(TARGET / 'draft_content.json').as_posix(),
                         draft_new_version=self.data['new_version'], tm_draft_create=self.created,
                         tm_draft_modified=self.created, tm_duration=self.us(FRAMES),
                         draft_is_invisible=False, streaming_edit_draft_ready=True)
        self.tracks = self.data['tracks']
        self.materials = self.data['materials']

    def track(self, name, kind='audio'):
        self.tracks.append(dict(id=uid(), attribute=0, flag=0, type=kind, name=name, is_default_name=False, segments=[]))

    def us(self,frame):
        return round(frame*1_000_000/self.cfg['fps'])

    def clip(self, filename, start, stop, gain=1.):
        track = self.tracks[-1]
        is_video = track['type'] == 'video'
        path = (self.target / 'Media' / filename).as_posix()
        duration = self.us(stop) - self.us(start)
        local_id, material_id, speed_id = uid(), uid(), uid()
        assert 0 <= start < stop <= self.length
        assert ((self.stage/'Media') / filename).is_file()
        if track['segments']:
            last = track['segments'][-1]['target_timerange']
            assert last['start'] + last['duration'] <= self.us(start), filename
        asset_us=self.us(self.length) if is_video else duration
        media = dict(id=material_id, duration=asset_us, local_material_id=local_id, path=path,
                     category_id='', category_name='local')
        if is_video:
            crop = dict(upper_left_x=0., upper_left_y=0., upper_right_x=1., upper_right_y=0.,
                        lower_left_x=0., lower_left_y=1., lower_right_x=1., lower_right_y=1.)
            media.update(material_id=material_id, material_name=filename, type='video', width=self.cfg["width"],
                         height=self.cfg["height"], has_audio=False, check_flag=63487, crop=crop, crop_ratio='free',
                         crop_scale=1., media_path='', audio_fade=None)
            self.materials['videos'].append(media)
        else:
            media.update(name=filename, music_id=material_id, type='extract_music', check_flag=3,
                         app_id=0, copyright_limit_type='none', effect_id='', formula_id='',
                         source_platform=0, wave_points=[])
            self.materials['audios'].append(media)
        self.materials['speeds'].append(dict(id=speed_id, curve_speed=None, mode=0, speed=1., type='speed'))
        source = dict(start=self.us(start) if is_video else 0, duration=duration)
        target = dict(start=self.us(start), duration=duration)
        segment = dict(id=uid(), material_id=material_id, source_timerange=source,
                       target_timerange=target, render_index=len(self.tracks) - 1, track_render_index=0,
                       track_attribute=0, visible=True, speed=1., volume=gain, last_nonzero_volume=gain or 1.,
                       reverse=False, is_tone_modify=False, common_keyframes=[], keyframe_refs=[],
                       extra_material_refs=[speed_id], enable_adjust=True, enable_color_correct_adjust=False,
                       enable_color_curves=True, enable_color_match_adjust=False, enable_color_wheels=True,
                       enable_lut=True, enable_smart_color_adjust=False, clip=None, hdr_settings=None)
        if is_video:
            segment['clip'] = dict(alpha=1., rotation=0., flip=dict(horizontal=False, vertical=False),
                                   scale=dict(x=1., y=1.), transform=dict(x=0., y=0.))
            segment['uniform_scale'] = dict(on=True, value=1.)
            segment['hdr_settings'] = dict(intensity=1., mode=1, nits=1000)
        track['segments'].append(segment)
        item = dict(id=local_id, file_Path=path, extra_info=filename, duration=asset_us, type=0,
                    metetype='video' if is_video else 'music', height=self.cfg["height"] if is_video else 0,
                    width=self.cfg["width"] if is_video else 0, create_time=self.created // 1_000_000,
                    import_time=self.created // 1_000_000, import_time_ms=self.created,
                    item_source=1, md5='', roughcut_time_range=dict(start=-1, duration=-1),
                    sub_time_range=dict(start=-1, duration=-1))
        self.meta['draft_materials'][0]['value'].append(item)

    def save(self):
        self.meta['draft_timeline_materials_size'] = sum(f.stat().st_size for f in (self.stage/'Media').iterdir())
        write_json(self.stage / 'draft_content.json', self.data)
        write_json(self.stage / 'draft_meta_info.json', self.meta)


