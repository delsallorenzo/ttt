// Disegna l'icona dell'app: swift mac/tools/icon.swift OUT.png (1024x1024)
import AppKit

let size: CGFloat = 1024
let img = NSImage(size: NSSize(width: size, height: size))
img.lockFocus()
let inset: CGFloat = 100  // margine della griglia icone macOS
let rect = NSRect(x: inset, y: inset, width: size - 2 * inset, height: size - 2 * inset)
let path = NSBezierPath(roundedRect: rect, xRadius: 185, yRadius: 185)
NSGradient(colors: [NSColor(calibratedRed: 0.36, green: 0.55, blue: 1.0, alpha: 1),
                    NSColor(calibratedRed: 0.42, green: 0.30, blue: 0.92, alpha: 1)])!
    .draw(in: path, angle: -60)
// quadrante: anello sottile e lancette
NSColor(white: 1, alpha: 0.22).setStroke()
let ring = NSBezierPath(ovalIn: rect.insetBy(dx: 120, dy: 120)); ring.lineWidth = 18; ring.stroke()
let style = NSMutableParagraphStyle(); style.alignment = .center
let font = NSFont.systemFont(ofSize: 250, weight: .heavy)
let text = NSAttributedString(string: "TTT", attributes: [.font: font, .foregroundColor: NSColor.white,
                                                          .paragraphStyle: style, .kern: -6])
let h = text.size().height
text.draw(in: NSRect(x: rect.minX, y: rect.midY - h / 2 - 10, width: rect.width, height: h))
img.unlockFocus()
let rep = NSBitmapImageRep(data: img.tiffRepresentation!)!
try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
