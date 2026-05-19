from app.services.rtsp_service import RTSPStreamHandler


class StreamManager:

    streams = {}

    @classmethod
    def start_stream(cls, stream_id, rtsp_url):

        if stream_id in cls.streams:
            return False

        stream = RTSPStreamHandler(
            stream_id,
            rtsp_url
        )

        stream.start()

        cls.streams[stream_id] = stream

        return True

    @classmethod
    def stop_stream(cls, stream_id):

        if stream_id not in cls.streams:
            return False

        cls.streams[stream_id].stop()

        del cls.streams[stream_id]

        return True

    @classmethod
    def get_streams(cls):

        return list(cls.streams.keys())