defmodule Fixture.Token do
  def sign(claims), do: :crypto.sign(:ecdsa, :sha256, claims, key())
end
