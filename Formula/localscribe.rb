class Localscribe < Formula
  desc "Compare local speech recognition models in a Mac desktop app"
  homepage "https://github.com/mozanaydin/LocalScribe"
  url "https://github.com/mozanaydin/LocalScribe/archive/refs/tags/v0.1.2.tar.gz"
  sha256 "097dd144530b2fff64e1f1903e1df065ba9cc9c1dd86914357b505d820c559a7"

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
