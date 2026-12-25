// Joins the frames from film.mjs: swift encode.swift FRAMES_DIR OUT.mp4 OUT.gif GIF_SCENES
import AVFoundation
import AppKit
import ImageIO
import UniformTypeIdentifiers

let args = CommandLine.arguments
let root = URL(fileURLWithPath: args[1])
let fps: Int32 = 30, width = 1920, height = 1080
let files = FileManager.default
func frames(_ scene: String) -> [URL] {
    let dir = root.appendingPathComponent(scene)
    return try! files.contentsOfDirectory(at: dir, includingPropertiesForKeys: nil)
        .filter { $0.pathExtension == "jpg" }.sorted { $0.lastPathComponent < $1.lastPathComponent }
}
func image(_ url: URL) -> CGImage {
    CGImageSourceCreateImageAtIndex(CGImageSourceCreateWithURL(url as CFURL, nil)!, 0, nil)!
}
let order = ["a_board", "c_run", "d_email", "b_slider", "e_page", "f_end"]

let movie = URL(fileURLWithPath: args[2])
try? files.removeItem(at: movie)
let writer = try! AVAssetWriter(outputURL: movie, fileType: .mp4)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
    AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: width, AVVideoHeightKey: height,
    AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: 5_000_000, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel],
])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
    kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
    kCVPixelBufferWidthKey as String: width, kCVPixelBufferHeightKey as String: height,
])
writer.shouldOptimizeForNetworkUse = true
writer.add(input)
writer.startWriting()
writer.startSession(atSourceTime: .zero)
var count: Int64 = 0
for url in order.flatMap(frames) {
    autoreleasepool {
        while !input.isReadyForMoreMediaData { usleep(2000) }
        var buffer: CVPixelBuffer?
        CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &buffer)
        CVPixelBufferLockBaseAddress(buffer!, [])
        let context = CGContext(data: CVPixelBufferGetBaseAddress(buffer!), width: width, height: height, bitsPerComponent: 8,
            bytesPerRow: CVPixelBufferGetBytesPerRow(buffer!), space: CGColorSpace(name: CGColorSpace.sRGB)!,
            bitmapInfo: CGImageAlphaInfo.premultipliedFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
        context.draw(image(url), in: CGRect(x: 0, y: 0, width: width, height: height))
        CVPixelBufferUnlockBaseAddress(buffer!, [])
        adaptor.append(buffer!, withPresentationTime: CMTime(value: count, timescale: fps))
        count += 1
    }
}
input.markAsFinished()
let done = DispatchSemaphore(value: 0)
writer.finishWriting { done.signal() }
done.wait()
print("video", Double(count) / Double(fps), "s", writer.status == .completed ? "ok" : "\(String(describing: writer.error))")

// The GIF: every third frame of the chosen scenes, 800 px wide.
let picked = args[4].split(separator: ",").flatMap { frames(String($0)) }.enumerated().filter { $0.offset % 3 == 0 }.map(\.element)
let gif = CGImageDestinationCreateWithURL(URL(fileURLWithPath: args[3]) as CFURL, UTType.gif.identifier as CFString, picked.count, nil)!
CGImageDestinationSetProperties(gif, [kCGImagePropertyGIFDictionary: [kCGImagePropertyGIFLoopCount: 0]] as CFDictionary)
for url in picked {
    autoreleasepool {
        let context = CGContext(data: nil, width: 800, height: 450, bitsPerComponent: 8, bytesPerRow: 0,
            space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
        context.interpolationQuality = .high
        context.draw(image(url), in: CGRect(x: 0, y: 0, width: 800, height: 450))
        CGImageDestinationAddImage(gif, context.makeImage()!, [kCGImagePropertyGIFDictionary: [kCGImagePropertyGIFDelayTime: 0.1]] as CFDictionary)
    }
}
print("gif", picked.count, "frames", CGImageDestinationFinalize(gif) ? "ok" : "failed")
