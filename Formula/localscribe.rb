class Localscribe < Formula
  desc "Compare local speech recognition models in a Mac desktop app"
  homepage "https://github.com/mozanaydin/LocalScribe"
  url "https://github.com/mozanaydin/LocalScribe/archive/refs/tags/v0.1.3.tar.gz"
  sha256 "ccb54fa256ffb5eb08df8f3541e5df11011e9d0f624617e95d948ecfedd3395d"

  depends_on :macos
  depends_on arch: :arm64
  depends_on "ffmpeg"
  depends_on "uv"
  depends_on "whisper.cpp"

  def install
    system "bash", "build.sh", buildpath/"LocalScribe.app"
    prefix.install "LocalScribe.app"
    (bin/"localscribe").write <<~SH
      #!/bin/bash
      exec /usr/bin/open "#{opt_prefix}/LocalScribe.app"
    SH
  end

  def caveats
    <<~EOS
      Run localscribe to launch. To open it from Finder, drag the app
      from #{opt_prefix} to Applications while holding Command and Option
      to create an alias. The first launch needs internet for dependencies.
    EOS
  end

  test do
    system "/usr/bin/codesign", "--verify", prefix/"LocalScribe.app"
  end
end
