class Gwa < Formula
  include Language::Python::Virtualenv

  desc "Git Workflow Automator CLI"
  homepage "https://github.com/badcaptain0001/gcli"
  url "https://github.com/badcaptain0001/gcli/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "836057d5396fab00e3b81ae1541eac0bdb4f57c1833bfc83ff09aaacc1088354"
  license "MIT"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "Git Workflow Automator", shell_output("#{bin}/gwa --help")
  end
end
