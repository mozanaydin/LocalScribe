class Localscribe < Formula
  desc "Compare local speech recognition models in a Mac desktop app"
  homepage "https://github.com/mozanaydin/LocalScribe"
  url "https://github.com/mozanaydin/LocalScribe/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "b726e64a311c6c6c32d2a0d282fedc8f90030647bcb7a07e78cfb5b33f42675d"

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
