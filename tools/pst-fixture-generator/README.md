# Synthetic PST fixture

This tool creates a small Unicode PST containing three invented messages, nested folders, plain/HTML body samples, and inert synthetic attachment bytes. It contains no real mailbox data. The PST output is ignored by Git.

From this directory, clone and build the pinned writer once, then run `npm run generate`:

```sh
git clone https://github.com/johnmcmillan/pst-writer.git pst-writer
git -C pst-writer checkout a6488b441d6b38e370552d53ee41baeef6b74a84
cd pst-writer && npm install && cd ..
npm run generate
```

The default output is `tests/fixtures/mailmind-synthetic.pst`. An optional output path can be passed to `npm run generate -- /absolute/path/to/file.pst`.

The fixture writer is pinned to commit `a6488b441d6b38e370552d53ee41baeef6b74a84` of [pst-writer](https://github.com/johnmcmillan/pst-writer). It writes a new PST and does not read or modify existing archives. MailMind's parser is the reader used to verify the generated fixture.
