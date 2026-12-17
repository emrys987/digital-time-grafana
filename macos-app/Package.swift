// swift-tools-version: 5.10
import PackageDescription

let package = Package(
    name: "DigitalTimeBar",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .executable(name: "DigitalTimeBar", targets: ["DigitalTimeBar"])
    ],
    targets: [
        .executableTarget(
            name: "DigitalTimeBar",
            path: "Sources",
            exclude: ["DigitalTimeWidget.swift", "WidgetActions.swift"]
        ),
        .testTarget(
            name: "DigitalTimeBarTests",
            dependencies: ["DigitalTimeBar"],
            path: "Tests"
        )
    ]
)
