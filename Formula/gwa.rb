class Gwa < Formula
  include Language::Python::Virtualenv

  desc "Git Workflow Automator CLI"
  homepage "https://github.com/rishabh/gcli"
  url "https://github.com/rishabh/gcli/archive/refs/tags/v0.1.0.tar.gz"
  sha256 "REPLACE_WITH_RELEASE_TARBALL_SHA256"
  license "MIT"

  depends_on "python@3.12"

  def install
    virtualenv_install_with_resources
  end

  test do
    assert_match "Git Workflow Automator", shell_output("#{bin}/gwa --help")
  end
end
