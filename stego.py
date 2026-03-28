import cv2
import numpy as np
import jpegio as jio
import argparse
from scipy.fftpack import dct, idct
import pywt
from skimage import filters



# ------------------------------------------------------------
# Utility Functions
# ------------------------------------------------------------

def bytes_to_bits(data):
    return ''.join(format(b, '08b') for b in data)


def bits_to_bytes(bits):

    out = []

    for i in range(0, len(bits), 8):

        byte = bits[i:i+8]

        if len(byte) < 8:
            break

        out.append(int(byte, 2))

    return bytes(out)


def add_length_header(data):

    length = len(data)

    return length.to_bytes(4, "big") + data


def remove_length_header(data):

    length = int.from_bytes(data[:4], "big")

    return data[4:4+length]


# ------------------------------------------------------------
# Adaptive Edge LSB
# ------------------------------------------------------------

class AdaptiveLSB:

    @staticmethod
    def capacity(input_path):

        image = cv2.imread(input_path)
        edges = cv2.Canny(image,100,200)

        pixels = np.sum(edges > 0)

        return pixels * 3 // 8


    @staticmethod
    def embed(input_path, output_path, secret):

        image = cv2.imread(input_path)

        secret = add_length_header(secret)
        bits = bytes_to_bits(secret)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray,100,200)

        img = image.copy()
        i = 0

        for y in range(img.shape[0]):
            for x in range(img.shape[1]):

                if edges[y,x] > 0:

                    for c in range(3):

                        if i >= len(bits):
                            cv2.imwrite(output_path,img)
                            return

                        img[y,x,c] = (img[y,x,c] & 0xFE) | int(bits[i])
                        i += 1

        cv2.imwrite(output_path,img)


    @staticmethod
    def decode(input_path):

        image = cv2.imread(input_path)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray,100,200)

        bits = []
        needed_bits = None

        for y in range(image.shape[0]):
            for x in range(image.shape[1]):

                if edges[y,x] > 0:

                    for c in range(3):

                        bits.append(str(image[y,x,c] & 1))

                        if len(bits) == 32 and needed_bits is None:

                            header = bits_to_bytes(''.join(bits))
                            msg_len = int.from_bytes(header,"big")

                            needed_bits = 32 + msg_len*8

                        if needed_bits and len(bits) >= needed_bits:

                            data = bits_to_bytes(''.join(bits))
                            return remove_length_header(data)

        return b""
# ------------------------------------------------------------
# DCT Steganography
# ------------------------------------------------------------

class DCTSteg:

    @staticmethod
    def capacity(input_path):

        jpeg = jio.read(input_path)
        coeffs = jpeg.coef_arrays[0]

        h,w = coeffs.shape

        usable = (h*w) - (h//8*w//8)

        return usable // 8
    
    @staticmethod
    def embed(input_path, output_path, secret):

        secret = add_length_header(secret)
        bits = bytes_to_bits(secret)

        jpeg = jio.read(input_path)

        coeffs = jpeg.coef_arrays[0]

        h, w = coeffs.shape

        i = 0

        for y in range(h):
            for x in range(w):

                # skip DC coefficients
                if y % 8 == 0 and x % 8 == 0:
                    continue

                if i >= len(bits):
                    break

                c = coeffs[y, x]

                # avoid zero coefficients (F5 idea)
                if c == 0:
                    continue

                bit = int(bits[i])

                if (c & 1) != bit:

                    if c > 0:
                        coeffs[y, x] -= 1
                    else:
                        coeffs[y, x] += 1

                i += 1

            if i >= len(bits):
                break

        jpeg.coef_arrays[0] = coeffs

        jio.write(jpeg, output_path)


    @staticmethod
    def decode(image_path):

        jpeg = jio.read(image_path)

        coeffs = jpeg.coef_arrays[0]

        h, w = coeffs.shape

        bits = []

        for y in range(h):
            for x in range(w):

                if y % 8 == 0 and x % 8 == 0:
                    continue

                c = coeffs[y, x]

                if c == 0:
                    continue

                bits.append(str(abs(c) & 1))

        bitstream = ''.join(bits)

        header = bitstream[:32]

        msg_len = int.from_bytes(bits_to_bytes(header), "big")

        payload = bitstream[32:32 + msg_len * 8]

        return bits_to_bytes(payload)

# ------------------------------------------------------------
# Wavelet Steganography
# ------------------------------------------------------------
class WaveletSteg:

    DELTA = 50
    HEADER_REPEAT = 7


    @staticmethod
    def capacity(input_path):

        image = cv2.imread(input_path)
        h, w, _ = image.shape

        coeffs = (h // 2) * (w // 2)
        usable = coeffs - (32 * WaveletSteg.HEADER_REPEAT)

        return max(0, usable // 8)


    @staticmethod
    def embed(input_path, output_path, secret):

        image = cv2.imread(input_path)

        secret = add_length_header(secret)
        bits = bytes_to_bits(secret)

        header = bits[:32] * WaveletSteg.HEADER_REPEAT
        payload = bits[32:]

        bitstream = header + payload

        capacity_bits = WaveletSteg.capacity(input_path) * 8

        if len(bitstream) > capacity_bits:
            raise ValueError("Message too large for this image")

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float64)

        LL, (LH, HL, HH) = pywt.dwt2(gray, 'haar')

        delta = WaveletSteg.DELTA

        i = 0

        for y in range(LH.shape[0]):
            for x in range(LH.shape[1]):

                if i >= len(bitstream):
                    break

                coeff = LH[y, x]

                base = np.round(coeff / (2 * delta)) * (2 * delta)

                bit = int(bitstream[i])

                LH[y, x] = base + bit * delta

                i += 1

            if i >= len(bitstream):
                break

        result = pywt.idwt2((LL, (LH, HL, HH)), 'haar')

        result = np.clip(result, 0, 255).astype(np.uint8)

        result = cv2.cvtColor(result, cv2.COLOR_GRAY2BGR)

        cv2.imwrite(output_path, result)


    @staticmethod
    def decode(input_path):

        image = cv2.imread(input_path)

        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY).astype(np.float64)

        LL, (LH, HL, HH) = pywt.dwt2(gray, 'haar')

        delta = WaveletSteg.DELTA

        bits = []

        for y in range(LH.shape[0]):
            for x in range(LH.shape[1]):

                coeff = LH[y, x]

                r = coeff % (2 * delta)

                bit = '1' if r >= delta else '0'

                bits.append(bit)

        bits = ''.join(bits)

        # reconstruct header
        header_bits = []

        for i in range(32):

            votes = []

            for r in range(WaveletSteg.HEADER_REPEAT):
                idx = i + r * 32
                if idx < len(bits):
                    votes.append(bits[idx])

            header_bits.append('1' if votes.count('1') > votes.count('0') else '0')

        header_bits = ''.join(header_bits)

        msg_len = int.from_bytes(bits_to_bytes(header_bits), "big")

        if msg_len <= 0 or msg_len > 100000:
            return b""

        start = 32 * WaveletSteg.HEADER_REPEAT
        end = start + msg_len * 8

        payload = bits[start:end]

        return bits_to_bytes(payload)
# ------------------------------------------------------------
# Method selector
# ------------------------------------------------------------

METHODS = {
    "adaptive_lsb": AdaptiveLSB,
    "dct": DCTSteg,
    "wavelet": WaveletSteg
}


# ------------------------------------------------------------
# CLI
# ------------------------------------------------------------

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("mode",choices=["capacity","embed","decode"])
    parser.add_argument("input")
    parser.add_argument("method")

    parser.add_argument("--output")
    parser.add_argument("--message")

    args = parser.parse_args()

    method = METHODS[args.method]


    if args.mode == "capacity":

        cap = method.capacity(args.input)
        print("Capacity:",cap,"bytes")


    elif args.mode == "embed":

        if not args.output:
            raise ValueError("Output path required")

        if not args.message:
            raise ValueError("Message required")

        method.embed(
            args.input,
            args.output,
            args.message.encode()
        )

        print("Message embedded")


    elif args.mode == "decode":

        msg = method.decode(args.input)

        print("Decoded:",msg.decode(errors="ignore"))

if __name__ == "__main__":
    main()