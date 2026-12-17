"""Publish checked reports under immutable revision identities in independent sessions."""
from dataclasses import dataclass
import hashlib
import json
from threading import RLock


class Rejected(ValueError):
    pass


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


@dataclass(frozen=True)
class Revision:
    route: str
    case: str
    mode: str
    files: tuple

    @property
    def key(self):
        return hashlib.sha256(json.dumps([self.route,self.case,self.mode,self.files],
                                         separators=(',',':')).encode()).hexdigest()

    @classmethod
    def capture(cls,route,case,mode,folder):
        files=tuple((str(p.relative_to(folder)),digest(p)) for p in sorted(folder.rglob('*')) if p.is_file())
        if not files or any(p.is_symlink() for p in folder.rglob('*')):
            raise Rejected('empty or linked revision')
        return cls(route,case,mode,files)

    def verify(self,folder):
        if self.capture(self.route,self.case,self.mode,folder)!=self:
            raise Rejected('stale revision')


class Session:
    def __init__(self):
        self.lock=RLock()
        self.generation=0
        self.active=None
        self.latest=None

    def activate(self,revision,folder):
        # The trusted manifest originates at successful validation, never at load.
        with self.lock:
            revision.verify(folder)
            self.generation+=1
            self.active=(revision,folder)
            self.latest=None

    def evaluate(self,compute,cancel):
        with self.lock:
            if self.active is None or cancel.is_set():
                raise Rejected('inactive or cancelled')
            revision,folder=self.active
            ticket=self.generation
            revision.verify(folder)
        result=compute(revision,folder)
        with self.lock:
            if ticket!=self.generation or cancel.is_set():
                raise Rejected('superseded or cancelled')
            revision.verify(folder)
            self.latest=(revision.key,bytes(result))
            return self.latest
