import framebuf


class SSD1306_I2C:
    def __init__(self, width, height, i2c, address=0x3C):
        self.width = width
        self.height = height
        self.i2c = i2c
        self.address = address
        self.buffer = bytearray((height // 8) * width)
        self.framebuffer = framebuf.FrameBuffer(
            self.buffer, width, height, framebuf.MONO_VLSB
        )
        self._initialize()

    def _command(self, value):
        self.i2c.writeto(self.address, bytes((0x80, value)))

    def _initialize(self):
        for command in (
            0xAE,
            0x20, 0x00,
            0x40,
            0xA1,
            0xA8, self.height - 1,
            0xC8,
            0xD3, 0x00,
            0xDA, 0x12,
            0xD5, 0x80,
            0xD9, 0xF1,
            0xDB, 0x30,
            0x81, 0xFF,
            0xA4,
            0xA6,
            0x8D, 0x14,
            0xAF,
        ):
            self._command(command)
        self.show()

    def fill(self, color):
        self.framebuffer.fill(color)

    def text(self, value, x, y, color=1):
        self.framebuffer.text(value, x, y, color)

    def show(self):
        self._command(0x21)
        self._command(0)
        self._command(self.width - 1)
        self._command(0x22)
        self._command(0)
        self._command((self.height // 8) - 1)
        self.i2c.writeto(self.address, b"\x40" + self.buffer)
